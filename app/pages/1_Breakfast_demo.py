"""Interactive three-family showcase using the pinned catalog and stored encoder."""
import sys
from html import escape
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
for path in (APP.parent, APP):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import streamlit as st  # noqa: E402

import ui  # noqa: E402
from basket.images import load_images  # noqa: E402
from basket.showcase import DemoCatalog, FAMILIES, UNITS, compare, nutrient_totals  # noqa: E402
from basket.storefront import grade_label, search_index  # noqa: E402

DEFAULTS = (2459, 365, 8649)
PORTIONS = (40, 200, 125)
NOUN = {'breakfast_cereals': 'cereal', 'plant_based_milk_alternatives': 'plant drink', 'yogurts': 'yogurt'}

ui.setup('Breakfast optimizer | Basket Optimizer')
catalog = st.cache_resource(DemoCatalog)()


@st.cache_resource(show_spinner=False)
def display_rows() -> dict:
    """Demo rows with grade label and photo stem, keyed by product group id."""
    images = load_images()
    return {gid: {**row, 'grade': grade_label(row['environmental_grade']), 'image': images.get(row['code']),
                  'brands': row['brands'], 'name': row['name']}
            for gid, row in catalog.rows.items()}


@st.cache_data(show_spinner=False)
def family_index(family: str) -> list:
    rows = display_rows()
    return search_index((gid, row) for gid, row in rows.items() if row['family'] == family)


rows = display_rows()
ui.header('breakfast')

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
        amounts.append(left.number_input(f'Portion ({unit})', 1, 2000, portion, key=family))
        locks.append(right.toggle('Keep this product', key='lock_' + family))
        ids.append(gid)

# ---------------------------------------------------------------- 2. limits
ui.section('2. Your limits', 'Swaps only enter when the score strictly improves')
with st.container(key='controls', border=True):
    swaps, limits = st.columns((1, 2.2), gap='large')
    with swaps:
        limit = st.segmented_control('Maximum swaps', [0, 1, 2, 3], default=1, key='limit', required=True,
                                     help='How many of the three products may change.')
        limit = 1 if limit is None else limit
    with limits:
        with st.expander('Whole-basket nutrient limits', icon='⚖️'):
            bounds = []
            for col, title in zip(st.columns(3), ('Maximum sugars', 'Minimum protein', 'Maximum salt')):
                bounds.append(col.number_input(title + ' (g)', min_value=0., value=None, step=0.1))
            keep_protein = st.checkbox('Keep at least the original basket protein', value=False,
                                       help='Uses the current basket total as the protein minimum '
                                            'when none is entered.')
if keep_protein and bounds[1] is None:
    bounds[1] = nutrient_totals([catalog.rows[i] for i in ids], amounts)['proteins']

# ---------------------------------------------------------------- 3. result
result = compare(catalog, ids, amounts, locks, limit, *bounds)
ui.section('3. Suggested basket', 'Equal weight per product; points are not emissions')
if result is None:
    ui.html('<div class="notice"><b>No feasible basket among the shortlisted swaps.</b> '
            'Check the nutrient limits, locks or change budget.</div>')
else:
    before = [rows[i] for i in ids]
    after = [rows[i] for i in result]
    changed = sum(i != j for i, j in zip(ids, result))
    mean_before = sum(r['environmental_score'] for r in before) / 3
    mean_after = sum(r['environmental_score'] for r in after) / 3
    t0, t1 = nutrient_totals(before, amounts), nutrient_totals(after, amounts)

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

    with st.expander('Product evidence and source flags', icon='🔎'):
        for a, b in zip(before, after):
            for r in ([a] if a == b else [a, b]):
                st.markdown(f"**{r['name']}**, {r['brands'] or 'brand unknown'}, barcode `{r['code']}`, "
                            f"Agribalyse {r['agribalyse_version']}")
                st.write(r['ingredients_text'])
                if r['environmental_missing_key_data']:
                    st.warning('Open Food Facts flags missing key environmental data for this score.')

ui.html('<div class="foot">Local prototype. Open Food Facts (ODbL; photos CC BY-SA). Three nearest frozen MiniLM '
        'neighbors per product, same family, unit and Agribalyse version. Only higher-score swaps enter the search. '
        'Each product counts equally in the mean; points do not measure emissions.<br>Format checks are approximate. '
        'Taste, allergies, dietary suitability, price and stock require separate evidence. Human substitution '
        'validation is pending.</div>')
