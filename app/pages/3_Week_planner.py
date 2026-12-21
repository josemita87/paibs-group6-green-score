"""Week planner: a week of meals that meets nutrition targets, cuts CO2 and stays close to your habits."""
import json
import sys
from dataclasses import replace
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
for path in (APP.parent, APP):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from basket import abatement, uncertainty  # noqa: E402
from basket.foods import DIET_PATTERNS, EAT_LANCET, IMPACT_LABELS, Foods  # noqa: E402
from basket.nutrition import LABELS, MINIMA, REPORTED_ONLY, Profile, targets  # noqa: E402
from basket.personas import PERSONAS, week  # noqa: E402
from basket.planner import (  # noqa: E402
    DAYS, MEALS, SLOTS, Request, baseline_items, evaluate, frontier, ladder, solve,
)

ui.setup('Week planner | Basket Optimizer')
foods = st.cache_resource(show_spinner='Loading the food table...')(Foods)()
REPORT = json.loads((APP.parent / 'data/foods_report.json').read_text())

USUAL, PLAN = '#8f9b95', '#12824c'          # validated pair: CVD dE >= 13, normal dE 18
INK, MUTED = '#17251d', '#5b6b62'
SERIES = alt.Scale(domain=['Usual week', 'Plan'], range=[USUAL, PLAN])

st.html("""<style>
.wk-hero { border-radius:20px; padding:26px 30px; color:#fff; box-shadow:0 4px 16px rgba(16,40,28,.08);
  background: radial-gradient(900px 260px at 90% -30%, rgba(244,164,11,.32), transparent 60%),
              linear-gradient(120deg, #0b3d2a 0%, #0f6b3f 60%, #12824c 100%); }
.wk-hero h1 { color:#fff; font-size:28px; font-weight:800; margin:4px 0 6px; padding:0; }
.wk-hero p { color:#d9efe1; margin:0; max-width:860px; font-size:15px; }
.wk-hero .eyebrow { display:inline-block; background:#f4a40b; color:#3b2600; font-weight:800; font-size:11.5px;
  letter-spacing:.06em; text-transform:uppercase; padding:3px 10px; border-radius:999px; }
.kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap:12px; margin:14px 0 4px; }
.kpi { background:#fff; border:1px solid #e3e9e4; border-radius:16px; padding:14px 16px; box-shadow:0 1px 2px rgba(16,40,28,.06); }
.kpi .lab { font-size:12px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; color:#5b6b62; }
.kpi .val { font-size:26px; font-weight:800; color:#17251d; line-height:1.15; margin-top:4px; }
.kpi .sub { font-size:13px; color:#5b6b62; margin-top:2px; }
.kpi .good { color:#0f6b3f; font-weight:700; } .kpi .bad { color:#a3401f; font-weight:700; }
table.week { width:100%; border-collapse:separate; border-spacing:6px; table-layout:fixed; }
table.week th { font-size:12.5px; color:#5b6b62; font-weight:700; text-align:left; padding:2px 4px; }
table.week td { background:#fff; border:1px solid #e3e9e4; border-radius:12px; padding:7px 8px; vertical-align:top;
  font-size:12.3px; line-height:1.3; }
table.week td.meal { background:transparent; border:none; font-weight:800; color:#0b3d2a; width:84px; font-size:13px; }
.it { margin:2px 0 5px; } .it .g { color:#5b6b62; font-size:11.5px; }
.it.new { border-left:3px solid #12824c; padding-left:5px; } .it.new b { color:#0b3d2a; }
.it .was { display:block; color:#8a958f; text-decoration:line-through; font-size:11px; }
.pill { display:inline-block; font-size:10.5px; font-weight:800; padding:0 6px; border-radius:999px; background:#dcefe2;
  color:#0b3d2a; margin-right:4px; letter-spacing:.03em; }
.note { color:#5b6b62; font-size:13px; }
</style>""")

ui.header('week')
st.html('<div class="wk-hero"><span class="eyebrow">Week planner · beyond one basket</span>'
        '<h1>A greener week you would actually eat</h1>'
        '<p>Start from a usual week. An exact optimizer (mixed-integer programming over '
        f'{len(foods.rows):,} generic foods with nutrients, prices and 12 environmental indicators) meets every '
        'EFSA nutrient target, respects your diet and moves only as far as you allow. Then it shows how much '
        'each change costs, how sure the saving is, and what it does to water, land and nitrogen.</p></div>')

# ----------------------------------------------------------------------------- controls
with st.container(key='card_controls', border=True):
    c1, c2, c3, c4 = st.columns(4, gap='medium')
    persona = c1.selectbox('Usual week', list(PERSONAS), format_func=lambda p: PERSONAS[p][0],
                           help='Illustrative weeks written by the team, not survey data.')
    c1.caption(PERSONAS[persona][1])
    pattern = c2.selectbox('Diet', list(DIET_PATTERNS), index=0, format_func=lambda p: p.capitalize(),
                           help='; '.join(f'{k}: {v}' for k, v in DIET_PATTERNS.items()))
    objective = c3.selectbox('Optimize for', ('co2', 'ef', 'cost', 'deviation'),
                             format_func={'co2': 'Lowest kg CO2e', 'ef': 'Lowest overall footprint (EF score)',
                                          'cost': 'Lowest cost', 'deviation': 'Closest to my week'}.get)
    country = c4.selectbox('Prices', (None, 'FR', 'ES'),
                           format_func={None: 'All Open Prices (mostly France)', 'FR': 'France',
                                        'ES': 'Spain where known'}.get)
    d1, d2, d3, d4 = st.columns(4, gap='medium')
    sex = d1.radio('Reference adult', ('female', 'male'), horizontal=True, format_func=str.capitalize)
    energy = d1.number_input('Energy (kcal/day)', 1400, 3500, 2000 if sex == 'female' else 2500, step=100)
    state = st.session_state
    if 'wk_changes_next' in state:                 # set by "find the fewest changes" on the previous run
        state.wk_changes = state.pop('wk_changes_next')
        state.wk_unlimited = False
    unlimited = d2.toggle('Any number of changes', False, key='wk_unlimited')
    max_changes = None if unlimited else d2.slider('Changes allowed per week', 0, 90, 10, key='wk_changes',
                                                   help='A slot (e.g. Tuesday lunch protein) whose food differs '
                                                        'from the usual week counts as one change.')
    budget_on = d3.toggle('Weekly budget', False)
    budget = d3.number_input('EUR per week', 20.0, 300.0, 70.0, step=5.0) if budget_on else None
    eat = d4.toggle('Planetary health limits (EAT-Lancet)', False,
                    help='Upper bounds per food group from the EAT-Lancet reference diet, scaled to energy.')
    b12 = d4.toggle('Daily B12 supplement', pattern == 'vegan',
                    help='Vegan diets cannot reach the B12 target from unfortified foods.')
    excluded = st.multiselect('Foods I will not eat', sorted(foods.rows, key=lambda c: foods.rows[c]['name_en']),
                              format_func=lambda c: foods.rows[c]['name_en'], placeholder='Search foods to exclude')

profile = Profile(sex=sex, energy_kcal=float(energy), b12_supplement=b12)
usual = week(persona)
usual_items = baseline_items(usual)
request = Request(profile=profile, pattern=pattern, objective=objective, country=country, baseline=usual,
                  max_changes=max_changes, max_cost_eur=budget, eat_lancet_bounds=eat, excluded=tuple(excluded),
                  time_limit=20.0)


@st.cache_data(show_spinner=False, max_entries=48)
def run(req: Request):
    return solve(foods, req)


@st.cache_data(show_spinner=False, max_entries=8)
def run_ladder(req: Request):
    return ladder(foods, req)


@st.cache_data(show_spinner=False, max_entries=8)
def run_frontier(req: Request):
    return frontier(foods, req, points=5)


@st.cache_data(show_spinner=False, max_entries=16)
def run_floor(req: Request):
    from basket.planner import adequacy_floor
    return adequacy_floor(foods, replace(req, max_changes=None, time_limit=20.0))


with st.spinner('Solving the week (MILP; up to 20 s with a change budget)...'):
    plan = run(request)
before = evaluate(foods, usual_items, request)
if plan.status in ('infeasible', 'timeout'):
    from basket.foods import allowed
    forced = sum(1 for code, _ in usual.values()
                 if code in excluded or not allowed(foods.rows[code]['tags'], pattern))
    extra = (f' Your usual week holds {forced} items that the {pattern} diet or your exclusions rule out, '
             f'so at least {forced} changes are needed before nutrition is even considered.' if forced else '')
    st.warning(plan.message + extra)
    if st.button('Find the fewest changes that work', type='primary'):
        with st.spinner('Searching the adequacy floor (binary search over feasibility problems)...'):
            found = run_floor(request)
        if found is None:
            st.error('No number of changes works with these settings: relax the budget, the diet or the limits.')
        else:
            state.wk_changes_next = found[0]
            st.rerun()
    st.stop()

after = evaluate(foods, plan.items, request)
options = abatement.measures(foods, usual_items, plan.items, country)
mc = uncertainty.compare(foods, usual_items, plan.items, measures=options)

# ----------------------------------------------------------------------------- headline
wb, wa = before['week'], after['week']
saved = wb['co2_kg'] - wa['co2_kg']
pct = 100 * saved / wb['co2_kg'] if wb['co2_kg'] else 0.0
sv = mc['saving']


def delta(value, good_when_negative=True, unit='', fmt='{:+.1f}'):
    good = (value < 0) == good_when_negative
    return f'<span class="{"good" if good else "bad"}">{fmt.format(value)}{unit}</span>'


status_note = 'optimal' if plan.status == 'optimal' else (
    f'within {100 * plan.gap:.1f} % of optimal' if plan.gap is not None else 'not proven optimal')
st.html(f"""<div class="kpis">
<div class="kpi"><div class="lab">Climate, per week</div><div class="val">{wa['co2_kg']:.1f} kg CO2e</div>
  <div class="sub">usual {wb['co2_kg']:.1f} · {delta(-pct, True, ' %')}</div></div>
<div class="kpi"><div class="lab">Saving, 90 % interval</div><div class="val">{sv['p05']:.1f}–{sv['p95']:.1f} kg</div>
  <div class="sub">P(real saving) = {100 * mc['probability_saving']:.0f} % · {saved * 52:.0f} kg CO2e / year</div></div>
<div class="kpi"><div class="lab">Food cost, per week</div><div class="val">{wa['cost_eur']:.0f} EUR</div>
  <div class="sub">usual {wb['cost_eur']:.0f} · {delta(wa['cost_eur'] - wb['cost_eur'], True, ' EUR')}</div></div>
<div class="kpi"><div class="lab">Nutrient adequacy</div><div class="val">{after['nutrition']['mar']:.0f} %</div>
  <div class="sub">usual {before['nutrition']['mar']:.0f} % · {len(before['nutrition']['below'])} targets missed →
  {len(after['nutrition']['below'])}</div></div>
<div class="kpi"><div class="lab">Changes to your week</div><div class="val">{plan.changes}</div>
  <div class="sub">of {len(usual)} usual items · {plan.solver} {status_note} in {plan.solve_seconds:.0f} s</div></div>
</div>""")

tabs = st.tabs(['📅 Your week', '🥗 Nutrition', '⚖️ Trade-offs', '📉 Abatement curve', '🎲 Uncertainty',
                '🌍 Beyond CO2', '🛒 Shopping list', '📖 Method and data'])

# ----------------------------------------------------------------------------- week grid
with tabs[0]:
    view = st.radio('Show', ('Plan', 'Usual week'), horizontal=True, label_visibility='collapsed')
    usual_by = {(d, m, s): (c, g) for (d, m, s), (c, g) in usual.items()}
    plan_by = {(it['day'], it['meal'], it['slot']): (it['code'], it['grams']) for it in plan.items}
    shown = plan_by if view == 'Plan' else usual_by
    order = {s: i for m in MEALS for i, (s, _, _) in enumerate(SLOTS[m])}
    def short(code):
        name = foods.rows[code]['name_en']
        return name.split(',')[0] if len(name) > 38 else name

    rows = []
    for m in MEALS:
        cells = [f'<td class="meal">{m.capitalize()}</td>']
        for d in DAYS:
            parts = []
            for (dd, mm, s), (code, grams) in sorted(shown.items(), key=lambda kv: order[kv[0][2]]):
                if (dd, mm) != (d, m):
                    continue
                old = usual_by.get((d, m, s))
                changed = view == 'Plan' and (old is None or old[0] != code)
                was = f'<span class="was">{short(old[0])}</span>' if changed and old else ''
                parts.append(f'<div class="it{" new" if changed else ""}"><b>{short(code)}</b> '
                             f'<span class="g">{grams:.0f} g</span>{was}</div>')
            if view == 'Plan':          # usual items whose slot the plan leaves empty
                for (dd, mm, s), (code, _) in usual_by.items():
                    if (dd, mm) == (d, m) and (d, m, s) not in plan_by:
                        parts.append(f'<div class="it"><span class="was">{short(code)}</span></div>')
            cells.append(f'<td>{"".join(parts) or "<span class=note>—</span>"}</td>')
        rows.append(f'<tr>{"".join(cells)}</tr>')
    st.html(f'<table class="week"><tr><th></th>{"".join(f"<th>{d}</th>" for d in DAYS)}</tr>{"".join(rows)}</table>')
    st.caption('Green bar: a food the plan changed (the usual food is struck through). Portions are optimized for '
               'every food, changed or not, within ordinary ranges for its role.')

# ----------------------------------------------------------------------------- nutrition
with tabs[1]:
    t = targets(profile)
    nb, na = before['nutrition'], after['nutrition']
    names = [n for n in na['ratios']]
    frame = pd.DataFrame(
        [{'Nutrient': LABELS[n][0], 'Week': side, '% of target': 100 * src['ratios'][n]}
         for n in names for side, src in (('Usual week', nb), ('Plan', na))])
    order_n = sorted(names, key=lambda n: nb['ratios'][n])
    left, right = st.columns((1.35, 1), gap='large')
    with left:
        st.markdown('**Average daily intake as % of the EFSA reference** (each target is a minimum)')
        base = alt.Chart(frame).encode(
            y=alt.Y('Nutrient:N', sort=[LABELS[n][0] for n in order_n], title=None),
            tooltip=['Nutrient', 'Week', alt.Tooltip('% of target:Q', format='.0f')])
        bars = base.mark_bar(height=7, cornerRadiusEnd=4).encode(
            x=alt.X('% of target:Q', scale=alt.Scale(domain=[0, 300], clamp=True), title='% of daily target'),
            color=alt.Color('Week:N', scale=SERIES, legend=alt.Legend(orient='top', title=None)),
            yOffset=alt.YOffset('Week:N', sort=['Usual week', 'Plan']))
        rule = alt.Chart(pd.DataFrame({'x': [100]})).mark_rule(color=INK, strokeDash=[4, 3]).encode(x='x:Q')
        st.altair_chart((bars + rule).properties(height=440), width='stretch')
        st.caption('Bars are clipped at 300 %. Vitamin D and iodine are reported below, not optimized: '
                   'sunlight and iodised salt supply most of them.')
    with right:
        st.markdown('**Limits** (% of the maximum; under 100 % is good)')
        lim = pd.DataFrame([{'Limit': LABELS[n][0], 'Week': side, '% of limit': 100 * src['limits'][n]}
                            for n in ('sat_fat_g', 'salt_g', 'sugars_g') for side, src in (('Usual week', nb), ('Plan', na))])
        lchart = alt.Chart(lim).mark_bar(height=9, cornerRadiusEnd=4).encode(
            y=alt.Y('Limit:N', title=None), x=alt.X('% of limit:Q', title='% of daily limit'),
            yOffset=alt.YOffset('Week:N', sort=['Usual week', 'Plan']),
            color=alt.Color('Week:N', scale=SERIES, legend=None),
            tooltip=['Limit', 'Week', alt.Tooltip('% of limit:Q', format='.0f')])
        st.altair_chart((lchart + rule).properties(height=150), width='stretch')
        st.markdown('**Planetary health diet (EAT-Lancet), g per day**')
        scale = profile.energy_kcal / 2500
        eat_rows = []
        for g, (label, ref, upper) in EAT_LANCET.items():
            for side, src in (('Usual week', before), ('Plan', after)):
                eat_rows.append({'Group': label, 'Week': side, 'g/day': src['eat_lancet_g_per_day'].get(g, 0),
                                 'Reference': ref * scale, 'Upper': upper * scale})
        eat_df = pd.DataFrame(eat_rows)
        ebars = alt.Chart(eat_df).mark_bar(height=6, cornerRadiusEnd=4).encode(
            y=alt.Y('Group:N', title=None, sort=[v[0] for v in EAT_LANCET.values()]),
            x=alt.X('g/day:Q', title='g per day (raw or dry weight)'),
            yOffset=alt.YOffset('Week:N', sort=['Usual week', 'Plan']),
            color=alt.Color('Week:N', scale=SERIES, legend=None),
            tooltip=['Group', 'Week', alt.Tooltip('g/day:Q', format='.0f'), alt.Tooltip('Reference:Q', format='.0f'),
                     alt.Tooltip('Upper:Q', format='.0f')])
        ticks = alt.Chart(eat_df.drop_duplicates('Group')).mark_tick(color=INK, thickness=2, size=16).encode(
            y=alt.Y('Group:N', sort=[v[0] for v in EAT_LANCET.values()]), x='Reference:Q')
        st.altair_chart((ebars + ticks).properties(height=330), width='stretch')
        st.caption('Black tick: EAT-Lancet reference intake scaled to your energy. Complete dishes are not split '
                   'into groups, so groups are under-counted when the week holds ready meals.')
    rep = pd.DataFrame([{'Nutrient': LABELS[n][0], 'Usual week': f"{100 * nb['reported'][n]:.0f} %",
                         'Plan': f"{100 * na['reported'][n]:.0f} %"} for n in REPORTED_ONLY])
    st.dataframe(rep, hide_index=True)

# ----------------------------------------------------------------------------- trade-offs
with tabs[2]:
    st.markdown('**How fast does the saving grow with effort?** The best week for each number of changes allowed, '
                'starting from the *adequacy floor*: the fewest changes that make the usual week meet every target.')
    if st.button('Compute the effort ladder (about a minute)', type='primary'):
        st.session_state.wk_ladder = request
    if st.session_state.get('wk_ladder') == request:
        def solver_note(step):
            p = step['plan']
            if step.get('kept'):
                return 'previous step kept'
            if p.status == 'optimal':
                return 'optimal'
            return f'within {100 * p.gap:.1f} % of optimal' if p.gap is not None else 'not proven optimal'

        with st.spinner('Solving one week per step...'):
            steps = run_ladder(replace(request, max_changes=None))
        if not steps:
            st.warning('No week meets every target with these settings.')
        else:
            ld = pd.DataFrame([{'Changes allowed': s['max_changes'], 'kg CO2e per week': s['plan'].totals['co2_kg'],
                                'EUR per week': s['plan'].totals['cost_eur'], 'Floor': s['floor'],
                                'Solver': solver_note(s)} for s in steps])
            usual_line = alt.Chart(pd.DataFrame({'y': [wb['co2_kg']], 'label': ['Usual week']})).mark_rule(
                color=USUAL, strokeDash=[5, 4], strokeWidth=2).encode(y='y:Q')
            usual_txt = alt.Chart(pd.DataFrame({'y': [wb['co2_kg']], 'label': [f"Usual week {wb['co2_kg']:.1f} kg"]})
                                  ).mark_text(align='left', dx=4, dy=-7, color=MUTED).encode(y='y:Q', text='label:N',
                                                                                          x=alt.value(4))
            line = alt.Chart(ld).mark_line(color=PLAN, strokeWidth=2, point=alt.OverlayMarkDef(size=70, color=PLAN)).encode(
                x=alt.X('Changes allowed:Q'), y=alt.Y('kg CO2e per week:Q', scale=alt.Scale(zero=True)),
                tooltip=['Changes allowed', alt.Tooltip('kg CO2e per week:Q', format='.1f'),
                         alt.Tooltip('EUR per week:Q', format='.0f'), 'Solver'])
            labels = alt.Chart(ld).mark_text(dy=-12, color=INK, fontSize=11).encode(
                x='Changes allowed:Q', y='kg CO2e per week:Q', text=alt.Text('kg CO2e per week:Q', format='.1f'))
            st.altair_chart((usual_line + usual_txt + line + labels).properties(height=320), width='stretch')
            if (ld['Solver'] != 'optimal').any():
                st.caption('Some steps reached the 20 s time limit: they show the best week found, with its proven gap, '
                           'or the previous step\'s week, which stays feasible; the true curve can only be lower.')
            floor = steps[0]
            first = next((s for s in steps if not s['floor']), None)
            bound = 'at least' if floor.get('exact', True) else 'at most'
            st.markdown(f"The usual week needs **{bound} {floor['max_changes']} changes** to meet every nutrient target"
                        f" (that week emits {floor['plan'].totals['co2_kg']:.1f} kg CO2e). "
                        + (f"With {steps[-1]['max_changes']} changes the week reaches "
                           f"{steps[-1]['plan'].totals['co2_kg']:.1f} kg CO2e "
                           f"({100 * (1 - steps[-1]['plan'].totals['co2_kg'] / wb['co2_kg']):.0f} % below usual)."
                           if first else ''))
    st.divider()
    st.markdown('**Cost against climate.** Each point is an exactly solved week: the cheapest week whose emissions stay '
                'under a cap (epsilon-constraint), with the same change budget and nutrient targets.')
    if st.button('Compute the cost–CO2 frontier (about a minute)'):
        st.session_state.wk_frontier = request
    if st.session_state.get('wk_frontier') == request:
        with st.spinner('Solving five weeks...'):
            points = run_frontier(request)
        if not points:
            st.warning('No feasible week for the frontier with these settings.')
        else:
            fr = pd.DataFrame([{'kg CO2e per week': p['co2_kg'], 'EUR per week': p['cost_eur'],
                                'Changes': p['changes'], 'Week': 'Frontier'} for p in points])
            marks = pd.DataFrame([{'kg CO2e per week': wb['co2_kg'], 'EUR per week': wb['cost_eur'], 'Week': 'Usual week'},
                                  {'kg CO2e per week': wa['co2_kg'], 'EUR per week': wa['cost_eur'], 'Week': 'Plan'}])
            fline = alt.Chart(fr).mark_line(color=INK, strokeWidth=2, point=alt.OverlayMarkDef(size=60, color=INK)).encode(
                x=alt.X('kg CO2e per week:Q', scale=alt.Scale(zero=False)), y=alt.Y('EUR per week:Q', scale=alt.Scale(zero=False)),
                tooltip=[alt.Tooltip('kg CO2e per week:Q', format='.1f'), alt.Tooltip('EUR per week:Q', format='.1f'), 'Changes'])
            pts = alt.Chart(marks).mark_point(size=160, filled=True, stroke='#fff', strokeWidth=2).encode(
                x='kg CO2e per week:Q', y='EUR per week:Q', color=alt.Color('Week:N', scale=SERIES,
                                                                           legend=alt.Legend(orient='top', title=None)),
                tooltip=['Week', alt.Tooltip('kg CO2e per week:Q', format='.1f'), alt.Tooltip('EUR per week:Q', format='.1f')])
            txt = alt.Chart(marks).mark_text(dx=10, align='left', color=INK).encode(
                x='kg CO2e per week:Q', y='EUR per week:Q', text='Week:N')
            st.altair_chart((fline + pts + txt).properties(height=340), width='stretch')
            cheap, green = points[0], points[-1]
            st.markdown(f"Along the frontier, going from {cheap['co2_kg']:.1f} to {green['co2_kg']:.1f} kg CO2e per week "
                        f"costs {green['cost_eur'] - cheap['cost_eur']:+.1f} EUR per week: an implicit carbon price of "
                        f"**{1000 * (green['cost_eur'] - cheap['cost_eur']) / max(cheap['co2_kg'] - green['co2_kg'], 1e-9):.0f} "
                        'EUR per tonne** for the last step of the curve averaged over its length.')

# ----------------------------------------------------------------------------- MACC
with tabs[3]:
    st.markdown('**Marginal abatement cost curve of your week.** Every bar is one replacement the optimizer made, '
                'summed over the week. Width: kg CO2e it avoids per year. Height: EUR it costs per kg avoided '
                '(below zero it also saves money). Read left to right: the cheapest climate action first.')
    bars = abatement.curve(options)
    if bars:
        bdf = pd.DataFrame(bars)
        bdf['x_mid'] = (bdf['x0'] + bdf['x1']) / 2
        rect = alt.Chart(bdf).mark_rect(color=PLAN, stroke='#fff', strokeWidth=2, opacity=.9).encode(
            x=alt.X('x0:Q', title='kg CO2e avoided per year (cumulative)'), x2='x1:Q',
            y=alt.Y('eur_per_kg:Q', title='EUR per kg CO2e avoided'), y2=alt.datum(0),
            tooltip=[alt.Tooltip('label:N', title='Replacement'), alt.Tooltip('kg_year:Q', title='kg CO2e per year', format='.1f'),
                     alt.Tooltip('eur_per_kg:Q', title='EUR per kg', format='.2f'),
                     alt.Tooltip('eur_per_tonne:Q', title='EUR per tonne', format='.0f')])
        zero = alt.Chart(pd.DataFrame({'y': [0]})).mark_rule(color=INK).encode(y='y:Q')
        price = alt.Chart(pd.DataFrame({'y': [0.08], 't': ['EU ETS ≈ 80 EUR/t (reference)']}))
        pline = price.mark_rule(color=MUTED, strokeDash=[4, 3]).encode(y='y:Q')
        ptxt = price.mark_text(align='right', dy=-7, color=MUTED).encode(y='y:Q', text='t:N', x=alt.value(800))
        st.altair_chart((rect + zero + pline + ptxt).properties(height=330), width='stretch')
    table = []
    for o, r in zip(options, mc.get('measures', [{}] * len(options))):
        table.append({'Change': o['label'], 'Times a week': o['occurrences'] or None,
                      'kg CO2e saved / week': round(o['co2_saved_kg'], 2),
                      'Extra EUR / week': round(o['extra_cost_eur'], 2),
                      'EUR per kg saved': None if o['eur_per_kg_saved'] is None else round(o['eur_per_kg_saved'], 2),
                      'P(saving is real)': None if r.get('probability_saving') is None else f"{100 * r['probability_saving']:.0f} %",
                      'Meals': ', '.join(o['meals'][:4])})
    st.dataframe(pd.DataFrame(table), hide_index=True, width='stretch')
    st.caption('Rows at the bottom add CO2: most are the price of nutritional adequacy (more dairy for calcium, '
               'more food where the usual week was short of energy). The options add up exactly to the difference '
               'between the two weeks.')

# ----------------------------------------------------------------------------- uncertainty
with tabs[4]:
    c1, c2 = st.columns((1.3, 1), gap='large')
    with c1:
        st.markdown(f"**Distribution of the weekly saving over {mc['draws']:,} Monte Carlo draws**")
        hist = alt.Chart(pd.DataFrame({'saving': mc['saving_samples']})).mark_bar(color=PLAN, cornerRadiusTopLeft=3,
                                                                                    cornerRadiusTopRight=3).encode(
            x=alt.X('saving:Q', bin=alt.Bin(maxbins=40), title='kg CO2e saved per week'),
            y=alt.Y('count():Q', title='Draws'), tooltip=[alt.Tooltip('count():Q', title='Draws')])
        q = pd.DataFrame({'x': [sv['p05'], sv['median'], sv['p95']], 't': ['5 %', 'median', '95 %']})
        qr = alt.Chart(q).mark_rule(color=INK, strokeDash=[4, 3]).encode(x='x:Q')
        qt = alt.Chart(q).mark_text(dy=-6, color=INK, align='left', dx=3).encode(x='x:Q', y=alt.value(8), text='t:N')
        st.altair_chart((hist + qr + qt).properties(height=300), width='stretch')
        st.markdown(f"Point estimate **{saved:.1f} kg**; median of the draws {sv['median']:.1f} kg; 90 % of draws between "
                    f"{sv['p05']:.1f} and {sv['p95']:.1f} kg. The saving is positive in "
                    f"**{100 * mc['probability_saving']:.0f} %** of draws.")
    with c2:
        st.markdown('**What drives the spread** (share of the variance of the saving)')
        shares = uncertainty.contributions(foods, usual_items, plan.items)
        if shares:
            sdf = pd.DataFrame(shares[:8])
            sdf['group'] = sdf['group'].str.replace('other:', 'no commodity: ', regex=False)
            st.altair_chart(alt.Chart(sdf).mark_bar(color=PLAN, height=12, cornerRadiusEnd=4).encode(
                y=alt.Y('group:N', sort='-x', title=None), x=alt.X('share:Q', axis=alt.Axis(format='%'), title=None),
                tooltip=['group', alt.Tooltip('share:Q', format='.0%')]).properties(height=260), width='stretch')
        st.caption('A commodity factor is shared by every food made from it: replacing beef with beef leaves the '
                   'factor in both weeks; replacing beef with lentils exposes the saving to both. The DQR bar is '
                   'the per-food data quality draw. Each bar varies one source alone, so the bars sum to less '
                   'than 100 %: the rest is their interaction.')
    st.markdown('**Two life-cycle databases, one commodity.** Agribalyse (France) against Poore & Nemecek (2018, '
                'global mean), on foods close to the farm commodity. The shared shift '
                f"(exp({REPORT['database_disagreement']['_common_log_offset']:.2f}) = "
                f"{__import__('math').exp(REPORT['database_disagreement']['_common_log_offset']):.2f}×) is removed; "
                'what remains sets each commodity factor.')
    dd = pd.DataFrame([{'Commodity': k, 'Poore & Nemecek': v['poore_kg_co2e_per_kg'],
                        'Agribalyse (median of anchors)': v['agribalyse_anchor_median'], 'Anchors': v['anchors'],
                        'Relative log ratio': v['relative_log_ratio'], 'Commodity sigma': v['sigma']}
                       for k, v in REPORT['database_disagreement'].items() if not k.startswith('_')])
    st.dataframe(dd, hide_index=True, width='stretch')

# ----------------------------------------------------------------------------- beyond CO2
with tabs[5]:
    st.markdown('**Does the plan shift the burden?** Change of every Agribalyse indicator between the usual week '
                'and the plan. Optimizing one indicator can raise another; this is where it shows.')
    imp = []
    for k, (label, unit) in IMPACT_LABELS.items():
        b, a = wb.get(k, 0), wa.get(k, 0)
        imp.append({'Indicator': label, 'Change': (a - b) / b if b else 0, 'Usual': f'{b:.3g} {unit}',
                    'Plan': f'{a:.3g} {unit}'})
    idf = pd.DataFrame(imp)
    st.altair_chart(alt.Chart(idf).mark_bar(height=12, cornerRadiusEnd=4).encode(
        y=alt.Y('Indicator:N', sort=list(idf['Indicator']), title=None),
        x=alt.X('Change:Q', axis=alt.Axis(format='%'), title='Change from the usual week'),
        color=alt.condition(alt.datum.Change < 0, alt.value(PLAN), alt.value('#c2591f')),
        tooltip=['Indicator', 'Usual', 'Plan', alt.Tooltip('Change:Q', format='+.0%')]).properties(height=320),
        width='stretch')
    st.caption('Green: lower than usual. Orange: higher. Values from the ADEME Agribalyse 3.1 synthesis, per kg of food '
               'as eaten, summed over the week.')
    split = pd.DataFrame([{'Source': lab, 'Week': side, 'kg CO2e': src['week'].get(col, 0)}
                          for col, lab in (('co2_fossil_kg', 'Fossil'), ('co2_biogenic_kg', 'Biogenic (methane...)'),
                                           ('co2_luc_kg', 'Land-use change'))
                          for side, src in (('Usual week', before), ('Plan', after))])
    st.markdown('**Where the kg CO2e come from**')
    st.altair_chart(alt.Chart(split).mark_bar(height=10, cornerRadiusEnd=4).encode(
        y=alt.Y('Source:N', title=None), x=alt.X('kg CO2e:Q', title='kg CO2e per week'),
        yOffset=alt.YOffset('Week:N', sort=['Usual week', 'Plan']),
        color=alt.Color('Week:N', scale=SERIES, legend=alt.Legend(orient='top', title=None)),
        tooltip=['Source', 'Week', alt.Tooltip('kg CO2e:Q', format='.2f')]).properties(height=170), width='stretch')

# ----------------------------------------------------------------------------- shopping list
with tabs[6]:
    agg = {}
    for it in plan.items:
        a = agg.setdefault(it['code'], {'grams': 0.0, 'times': 0})
        a['grams'] += it['grams']
        a['times'] += 1
    shop = []
    for code, a in sorted(agg.items(), key=lambda kv: -kv[1]['grams']):
        f = foods.rows[code]
        price = foods.price(f, country)
        products = ', '.join(f"{p['name']} ({p['brands']})" if p['brands'] else p['name'] for p in f['products'][:2])
        shop.append({'Food': f['name_en'], 'g per week': round(a['grams']), 'Meals': a['times'],
                     'EUR/kg': round(price, 2), 'EUR': round(price * a['grams'] / 1000, 2),
                     'Price from': f['price_source'].replace('_', ' '),
                     'kg CO2e': round(f['co2_kg'] * a['grams'] / 1000, 2),
                     'Packaged products in the catalog': products or '—'})
    sdf = pd.DataFrame(shop)
    st.dataframe(sdf, hide_index=True, width='stretch')
    priced = sum(foods.rows[c]['price_source'] == 'observed' for c in agg)
    st.caption(f'{priced} of {len(agg)} foods have an observed Open Prices median; the others take a raw '
               'counterpart converted by cooking yield or the median of their CIQUAL group. Cooked foods are '
               'weighed as eaten.')
    c1, c2 = st.columns(2)
    c1.download_button('Download the shopping list (CSV)', sdf.to_csv(index=False), 'shopping-list.csv', 'text/csv')
    c2.download_button('Download the plan (JSON)', json.dumps({
        'request': {'persona': persona, 'pattern': pattern, 'objective': objective, 'max_changes': max_changes,
                    'energy_kcal': energy, 'sex': sex, 'country': country},
        'items': plan.items, 'totals': plan.totals, 'nutrition_mar': plan.nutrition['mar'],
        'changes': plan.changes}, indent=2), 'week-plan.json', 'application/json')

# ----------------------------------------------------------------------------- method
with tabs[7]:
    counts = REPORT['price_source']
    st.markdown(f"""
**The problem.** Choose, for each of 7 days, a breakfast, lunch, dinner and snack, each made of slots
(a protein, a starch, vegetables or a complete dish, dessert...) filled with generic foods and portions,
so that the week meets every nutrient target while minimizing kg CO2e, the EF single score, cost, or the
departure from the usual week. It is a mixed-integer linear program: {plan.variables:,} variables in this
run, solved by {plan.solver} with a proven gap of {0 if plan.gap is None else 100 * plan.gap:.2f} % (the plan's
objective is at most that far from the best possible week). HiGHS solves weeks without a change budget, usually
in about 3 s; SCIP solves weeks with one, where it finds good weeks within the 20 s limit that HiGHS often misses.

**Constraints.** Daily energy within ±10 % and protein above the EFSA PRI; weekly averages above the EFSA
reference for fibre, 8 minerals and vitamins, omega-3 (ALA and EPA+DHA); saturated fat under 10 % of energy,
salt under 5 g, total sugars under 100 g per day. Variety (a main food at most twice a week, never twice a day),
diet pattern, foods excluded, budget, EAT-Lancet bounds, and a maximum number of changes from the usual week.

**Data** ({len(foods.rows):,} foods):
- ADEME **Agribalyse 3.1** synthesis — 16 environmental indicators per kg of food as eaten, with a data-quality
  rating (Licence Ouverte 2.0).
- ANSES **CIQUAL 2020** — 30 nutrients per 100 g, joined on the CIQUAL code (CC-BY 4.0, Zenodo 4770202).
- **Open Prices** — {sum(counts.get(k, 0) for k in ('observed',))} foods priced from 171,000 shelf prices linked by the
  Open Food Facts category taxonomy; {counts.get('raw_counterpart', 0)} from their raw counterpart and a cooking yield;
  the rest from their CIQUAL group median (ODbL).
- **Poore & Nemecek (2018)** via Our World in Data — global commodity footprints, used only to calibrate how far
  two databases disagree (CC-BY 4.0).
- **EFSA** dietary reference values, **WHO** and **ANSES** limits, the **EAT-Lancet** reference diet.

**What it cannot tell you.** Agribalyse values are category averages, not brands. Prices are medians of
mostly French shops. The usual weeks are illustrations, not survey data. Acceptability is approximated by
the number of changes and the departure from usual food-group amounts, not measured on people; the breakfast
benchmark of this project is where substitution acceptability is evaluated. Nutrient targets are population
references, not individual advice. Full method: `docs/MEAL_PLANNER.md`.
""")
