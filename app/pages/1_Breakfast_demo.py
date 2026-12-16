"""Interactive three-family showcase using the pinned catalog and stored encoder."""
import sys
from html import escape
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
for path in (APP.parent, APP):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import streamlit as st  # noqa: E402

import galaxy_view  # noqa: E402
import qr_view  # noqa: E402
import ui  # noqa: E402
import world_view  # noqa: E402
from basket import places  # noqa: E402
from basket.images import load_images  # noqa: E402
from basket.neighbourhood import family_neighbour_rate, galaxy  # noqa: E402
from basket.neighbourhood import better_than, disc, score_band  # noqa: E402
from basket.showcase import (  # noqa: E402
    BOUND_NAMES, FAMILIES, UNITS, DemoCatalog, best_option, enumerate_options,
    nutrient_totals, reachable_bounds,
)
from basket.storefront import grade_label, search_index  # noqa: E402

DEFAULTS = (2459, 365, 8649)
PORTIONS = (40, 200, 125)
NOUN = {'breakfast_cereals': 'cereal', 'plant_based_milk_alternatives': 'plant drink', 'yogurts': 'yogurt'}

ui.setup('Breakfast optimizer | Basket Optimizer')
ENCODER_LABELS = {'frozen': 'Frozen (step 6)', 'finetuned': 'Fine-tuned (step 7)'}
catalog = st.cache_resource(DemoCatalog)(st.session_state.get('encoder_choice') or 'frozen')


@st.cache_resource(show_spinner=False)
def display_rows() -> dict:
    """Demo rows with grade label and photo stem, keyed by product group id."""
    images = load_images()
    return {gid: {**row, 'grade': grade_label(row['environmental_grade']), 'image': images.get(row['code']),
                  'brands': row['brands'], 'name': row['name']}
            for gid, row in catalog.rows.items()}


@st.cache_data(show_spinner=False)
def neighbourhood(_catalog, group_id: int, encoder: str) -> list:
    """The family of one product, placed around it; cached per product and encoder."""
    return disc(_catalog, group_id)


@st.cache_resource(show_spinner=False)
def catalog_galaxy(_catalog, encoder: str) -> tuple:
    """Every displayed product on the family plane, and the neighbour rate."""
    return galaxy(_catalog), family_neighbour_rate(_catalog)


@st.cache_resource(show_spinner=False)
def selling_countries(_catalog) -> tuple:
    """Where every displayed product is sold: markers, and the coverage counts."""
    tags = places.load()
    codes = [row['code'] for row in _catalog.rows.values()]
    by_country, unresolved, listed = places.counts(tags, codes)
    return places.points(by_country), unresolved, listed, len(codes), tags


@st.cache_data(show_spinner=False)
def whole_band(_catalog) -> tuple:
    """The score histogram of every displayed product, for the impact banner."""
    return score_band(_catalog, None, 28)


@st.cache_data(show_spinner=False)
def family_index(family: str) -> list:
    rows = display_rows()
    return search_index((gid, row) for gid, row in rows.items() if row['family'] == family)


rows = display_rows()
ui.header('breakfast')
if 'breakfast_import' in st.session_state:
    st.session_state.update(st.session_state.pop('breakfast_import'))
    st.success('Loaded your shop basket with its portions, locks and limits.')
rejected = st.session_state.setdefault('rejected_swaps', set())

ui.html('<div class="hero"><span class="eyebrow">Breakfast optimizer</span>'
        '<h1>Compare a breakfast basket</h1>'
        '<p>Choose three products and see which swaps raise the published France-context environmental '
        'score within your limits.</p><div class="steps"><span><b>1</b>Pick a cereal, a plant drink and a yogurt</span>'
        '<span><b>2</b>Lock products and set limits</span><span><b>3</b>Read the suggested swaps</span></div>'
        '<div class="art">🥣</div></div>')

# ---------------------------------------------------------------- 1. the three slots
ui.section('1. Your breakfast', 'Type in a slot to change its product')
ids, amounts, locks = [], [], []
for number, (column, (family, title), unit, default, portion) in enumerate(
        zip(st.columns(3, gap='medium'), FAMILIES.items(), UNITS, DEFAULTS, PORTIONS), 1):
    slot_key = 'pick_' + family
    st.session_state.setdefault(slot_key, default)
    with column, st.container(key=f'slot_{family}', border=True):
        found = ui.typeahead(f'search_{family}', family_index(family), index_key=f'demo-{family}',
                             placeholder=f'Change {NOUN[family]}…', clear_on_select=True, limit=7)
        if found.selected and int(found.selected) in rows:
            st.session_state[slot_key] = int(found.selected)
        gid = st.session_state[slot_key]
        row = rows[gid]
        ui.html(f'<div class="slot-h" style="margin-top:10px"><span class="chip {family}">{number}. {escape(title)}</span>'
                f'{ui.eco_badge(row["grade"], row["environmental_score"])}</div>'
                + ui.img_tag(row['code'], row['image'], family, row['name'], 'pimg big')
                + f'<div class="pbrand">{escape(row["brands"] or "Brand not recorded")}</div>'
                f'<div class="pname">{escape(row["name"])}</div>')
        left, right = st.columns((1, 1), vertical_alignment='bottom')
        st.session_state.setdefault(family, float(portion))
        amounts.append(left.number_input(f'Portion ({unit})', min_value=0.0, max_value=2000.0,
                                         step=1.0, key=family))
        locks.append(right.toggle('Keep this product', key='lock_' + family))
        ids.append(gid)

if any(q <= 0 for q in amounts):
    st.warning('Enter a positive portion for each product.')
    st.stop()

# ---------------------------------------------------------------- 2. limits
ui.section('2. Your limits', 'Swaps only enter when the score strictly improves')
with st.container(key='controls', border=True):
    swaps, limits = st.columns((1, 2.2), gap='large')
    with swaps:
        limit = st.segmented_control('Maximum swaps', [0, 1, 2, 3], default=1, key='limit', required=True,
                                     help='How many of the three products may change.')
        limit = 1 if limit is None else limit
        st.segmented_control('Ranking model', list(ENCODER_LABELS), default='frozen', key='encoder_choice',
                             required=True, format_func=ENCODER_LABELS.get,
                             help='Frozen: the pretrained encoder. Fine-tuned: the same encoder trained '
                                  'with triplets on the train partition (data/finetuned_report.json).')
    with limits:
        with st.expander('Whole-basket nutrient limits', icon='⚖️'):
            bounds = []
            for col, name, title in zip(st.columns(3), BOUND_NAMES, ('Maximum sugars', 'Minimum protein', 'Maximum salt')):
                bounds.append(col.number_input(title + ' (g)', min_value=0., value=None, step=0.1, key='bound_' + name))
            keep_protein = st.checkbox('Keep at least the original basket protein', value=False, key='keep_original_protein',
                                       help='Uses the current basket total as the protein minimum '
                                            'when none is entered.')
if keep_protein and bounds[1] is None:
    bounds[1] = nutrient_totals([catalog.rows[i] for i in ids], amounts)['proteins']

# ---------------------------------------------------------------- 3. result
if rejected:
    st.button('Restore declined swaps', on_click=rejected.clear)
options = enumerate_options(catalog, ids, amounts, locks, rejected)
budgets = [best_option(options, k, bounds) for k in range(4)]
result = budgets[limit].ids if budgets[limit] else None
ui.section('3. Suggested basket', 'Equal weight per product; points are not emissions')
if result is None:
    ui.html('<div class="notice"><b>No feasible basket among the shortlisted swaps.</b> '
            'Check the nutrient limits, locks or change budget.</div>')
    fixes = reachable_bounds(options, limit, bounds)
    for name, value in fixes.items():
        label = 'minimum protein' if name == 'proteins' else f'maximum {name}'
        st.button(f'Use reachable {label}: {value:.3f} g', key='relax_' + name,
                  on_click=st.session_state.update, args=({'bound_' + name: value},))
    if not fixes:
        st.caption('Changing one nutrient bound alone cannot make this shortlist feasible.')
else:
    before = [rows[i] for i in ids]
    after = [rows[i] for i in result]
    changed = sum(i != j for i, j in zip(ids, result))
    mean_before = sum(r['environmental_score'] for r in before) / 3
    mean_after = sum(r['environmental_score'] for r in after) / 3
    t0, t1 = nutrient_totals(before, amounts), nutrient_totals(after, amounts)

    ui.html(ui.impact_banner(mean_after - mean_before, changed, whole_band(catalog),
                             mean_before, mean_after,
                             better_than(catalog, None, mean_before),
                             better_than(catalog, None, mean_after),
                             considered=limit > 0 and not all(locks)))

    kpis = st.columns(5)
    kpis[0].metric('Products changed', f'{changed} of 3')
    kpis[1].metric('Mean product score', f'{mean_after:.1f}', f'{mean_after - mean_before:+.1f} pts',
                   help=f'Before: {mean_before:.1f}. Published France-context score; higher is better.')
    for col, (key, name, better_low) in zip(kpis[2:], (('proteins', 'Protein', False), ('sugars', 'Sugars', True),
                                                      ('salt', 'Salt', True))):
        col.metric(f'{name} (basket)', f'{t1[key]:.2f} g', f'{t1[key] - t0[key]:+.2f} g',
                   delta_color='inverse' if better_low else 'normal',
                   help=f'Before: {t0[key]:.2f} g, scaled to the portions above.')

    cards = []
    for a, b, q, u, lock in zip(before, after, amounts, UNITS, locks):
        same = a is b or a['code'] == b['code']
        chip = ('<span class="chip lock">🔒 Locked</span>' if lock else
                '<span class="chip keep">Keep</span>' if same else '<span class="chip swap">↻ Suggested swap</span>')
        delta = b['environmental_score'] - a['environmental_score']
        gain = f'<span class="delta">+{delta:g} pts</span>' if delta > 0 else ''

        def side(r, label, css):
            return (f'<div class="swap-side {css}">{ui.img_tag(r["code"], r["image"], r["family"], r["name"])}'
                    f'<div class="t"><div class="lbl">{label}</div><div class="n">{escape(r["name"])}</div>'
                    f'<div class="b">{escape(r["brands"] or "Brand not recorded")}, {q} {u}</div>'
                    f'<div class="pmeta">{ui.eco_badge(r["grade"], r["environmental_score"])}</div></div></div>')

        cards.append(f'<div style="margin-bottom:12px"><div class="res-h">{ui.family_chip(a["family"])}{chip}{gain}</div>'
                     f'<div class="swap-row">{side(a, "Original", "")}<div class="arrow">→</div>'
                     f'{side(b, "Selected", "same" if same else "after")}</div></div>')
    ui.html(''.join(cards))

    for original, candidate in zip(ids, result):
        if original != candidate:
            st.button(f"Decline {rows[candidate]['name']} for {rows[original]['name']}",
                      key=f'decline_{original}_{candidate}', on_click=rejected.add,
                      args=((original, candidate),))

    ui.section('4. Why these products were shortlisted',
               'Each map holds one whole family; the centre is the product in that slot')
    maps = []
    for slot, (gid, row, locked) in enumerate(zip(ids, before, locks)):
        # read the shortlist back out of the options the search enumerated, so that
        # the map marks what the search considered and nothing else
        searched = sorted({option.ids[slot] for option in options} - {gid})
        shortlist = [] if limit == 0 else searched
        reason = ('Kept: this slot is locked, so no swap was considered' if locked
                  else 'No swap considered: the change budget is zero' if limit == 0
                  else 'Every suggestion here was declined' if not searched
                  and catalog.alternatives(gid) else None)
        maps.append(ui.neighbourhood_card(FAMILIES[row['family']], neighbourhood(catalog, gid, catalog.encoder_name),
                                          rows, gid, shortlist, reason))
    ui.html('<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">'
            + ''.join(maps) + '</div>')

    points, rate = catalog_galaxy(catalog, catalog.encoder_name)
    moves = [(a, b) for a, b in zip(ids, result) if a != b]
    ui.section('5. The whole catalog, as the encoder sees it',
               'One dot per product, placed by the stored vectors')
    ui.html(galaxy_view.card(points, galaxy_view.FAMILY_STYLE, rate, moves))

    marks, unresolved, listed, total, tags = selling_countries(catalog)
    chosen = {place for row in after
              for place in map(places.country_of, (tags.get(str(row['code'])) or {}).get('countries') or [])
              if place}
    ui.section('6. Where it comes from, and how to take it with you',
               'Open Food Facts place tags, and a code per product for a phone')
    world, codes = st.columns((2, 1), gap='medium')
    with world:
        ui.html(world_view.card(marks, unresolved, listed, total, highlight=chosen))
    with codes:
        base = st.text_input('Address visitors can reach', value='http://localhost:8512',
                             help='Shown inside each code. Use the laptop address on the '
                                  'expo network so a phone can open the product.')
        ui.html(qr_view.strip([row['code'] for row in after], base,
                              labels=[row['name'] for row in after], size=104))

    with st.expander('Product evidence and source flags', icon='🔎'):
        for a, b in zip(before, after):
            for r in ([a] if a == b else [a, b]):
                st.markdown(f"**{r['name']}**, {r['brands'] or 'brand unknown'}, barcode `{r['code']}`, "
                            f"Agribalyse {r['agribalyse_version']}")
                st.write(r['ingredients_text'])
                if r['environmental_missing_key_data']:
                    st.warning('Open Food Facts flags missing key environmental data for this score.')

with st.expander('Compare swap budgets'):
    comparison = []
    for k, option in enumerate(budgets):
        row = {'Allowed swaps': k, 'Outcome': 'Feasible' if option else 'Infeasible'}
        if option:
            row.update({'Actual swaps': option.changes, 'Mean score': round(option.score / len(ids), 2)})
            row.update({name + ' (g)': round(value, 3) for name, value in option.totals.items()})
        comparison.append(row)
    st.dataframe(comparison, hide_index=True)

ui.html('<div class="foot">Local prototype. Open Food Facts (ODbL; photos CC BY-SA). Three nearest '
        f"{'fine-tuned' if catalog.encoder_name == 'finetuned' else 'frozen'} MiniLM "
        'neighbors per product, same family, unit and Agribalyse version. Only higher-score swaps enter the search. '
        'Each product counts equally in the mean; points do not measure emissions.<br>Format checks are approximate. '
        'Taste, allergies, dietary suitability, price and stock require separate evidence. Human substitution '
        'validation is pending.</div>')
