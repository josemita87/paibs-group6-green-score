"""Any-basket optimizer: every aisle of the general catalog, with a climate receipt."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
for path in (APP.parent, APP):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from basket.general import AISLE_LABELS, AISLES, STAGES, GeneralCatalog  # noqa: E402
from basket.optimizer import Item, Limits, optimize  # noqa: E402
from basket.receipt import receipt  # noqa: E402

ui.setup('Any basket | Basket Optimizer')
catalog = st.cache_resource(show_spinner='Loading the general catalog...')(GeneralCatalog)()
state = st.session_state
state.setdefault('gb_items', [])
state.setdefault('gb_rejected', set())

# A weekly shop across aisles: (search text, aisle, quantity in g or ml).
EXAMPLE = (('Jambon', 'prepared_meats', 200), ('Emmental', 'cheeses', 150),
           ('chips', 'salty_snacks', 125), ('soja', 'plant_drinks', 1000),
           ('lentilles', 'legumes', 500), ('yaourt', 'yogurts', 500))


def add(code: str, quantity: float, locked: bool = False) -> None:
    gid = catalog.group_of(code)
    if gid is None or any(catalog.group_of(it['code']) == gid for it in state.gb_items):
        return
    state.gb_items.append({'code': code, 'quantity': float(quantity), 'locked': locked})


def load_example() -> None:
    state.gb_items = []
    state.gb_rejected = set()
    for query, aisle, quantity in EXAMPLE:
        hits = catalog.search(query, aisle=aisle, limit=1)
        if hits:
            add(hits[0]['code'], quantity)


if 'general_import' in state:  # a basket sent from the shop
    state.gb_items, state.gb_rejected = [], set()
    for code, quantity, locked in state.pop('general_import'):
        add(code, quantity, locked)
if not state.gb_items:
    load_example()

ui.header('any')
st.markdown('## Any basket, every aisle')
st.caption(f'{len(catalog.rows):,} product groups in {len({r["aisle"] for r in catalog.rows.values()})} '
           'aisles: meat, fish, cheese, legumes, bread, snacks, drinks, ready meals and breakfast. '
           'Alternatives come from the same frozen encoder as the breakfast page, inside one aisle.')

# ----------------------------------------------------------------------------- basket
left, right = st.columns((1.1, 1), gap='large')
with left:
    st.markdown('#### Your basket')
    for index, it in enumerate(list(state.gb_items)):
        row = catalog.rows[catalog.group_of(it['code'])]
        cols = st.columns((3.2, 1.2, 0.9, 0.5), vertical_alignment='center')
        cols[0].markdown(f"**{row['name']}**  \n<small>{AISLE_LABELS[row['aisle']]} · "
                         f"{row['co2_kg_per_kg']:.2f} kg CO2e/kg · score {row['environmental_score']:.0f}"
                         '</small>', unsafe_allow_html=True)
        it['quantity'] = cols[1].number_input(row['comparison_unit'], 1.0, 20000.0, it['quantity'],
                                              step=25.0, key=f'gq{it["code"]}')
        it['locked'] = cols[2].checkbox('Lock', it['locked'], key=f'gl{it["code"]}')
        if cols[3].button('✕', key=f'gx{it["code"]}'):
            state.gb_items.pop(index)
            st.rerun()
    st.button('Load the example basket', on_click=load_example)

with right:
    st.markdown('#### Add a product')
    aisle = st.selectbox('Aisle', [None, *[a for a, *_ in AISLES]],
                         format_func=lambda a: 'All aisles' if a is None else AISLE_LABELS[a])
    query = st.text_input('Search', placeholder='Name, brand or barcode')
    hits = catalog.search(query, aisle=aisle, limit=30)
    if hits:
        choice = st.selectbox('Product', hits, format_func=lambda r: f"{r['name']} — {r['brands'] or ''}")
        quantity = st.number_input(f"Quantity ({choice['comparison_unit']})", 1.0, 20000.0,
                                   float(choice['product_quantity'] or 250), step=25.0)
        if st.button('Add to basket', type='primary'):
            add(choice['code'], quantity)
            st.rerun()
    else:
        st.info('No product matches.')

# ----------------------------------------------------------------------------- settings
st.divider()
c1, c2, c3, c4 = st.columns(4)
objective = c1.radio('Optimize for', ('climate', 'score'),
                     format_func={'climate': 'Lowest kg CO2e', 'score': 'Highest environmental score'}.get)
max_changes = c2.slider('Most swaps', 0, max(1, len(state.gb_items)), min(3, len(state.gb_items)))
keep_protein = c3.checkbox('Keep at least the original protein')
budget = c4.checkbox('No extra cost', help='Swaps only where both prices are known, '
                                           'so the basket cannot cost more.')

items = [Item(catalog.group_of(it['code']), it['quantity'], it['locked']) for it in state.gb_items]
if not items:
    st.stop()
before_protein = sum(catalog.rows[i.group_id]['proteins_g_per_100'] * i.quantity / 100 for i in items)
limits = Limits(max_changes=max_changes, min_proteins_g=before_protein - 1e-6 if keep_protein else None,
                max_extra_cost_eur=0.0 if budget else None)
result = optimize(catalog, items, limits, objective, state.gb_rejected)
if budget and not result.changes:
    st.info('No swap keeps the cost the same. Open Prices covers 317 of the 2,179 groups, '
            'and a swap is allowed under this limit only when both products have a price. '
            'Untick "No extra cost" to see the swaps whose cost is unknown.')
if result.status == 'infeasible':
    st.warning(result.message + ' Unlock a product, allow more swaps or drop a limit.')
    st.stop()
rc = receipt(catalog, items, result.ids)

# ----------------------------------------------------------------------------- receipt
st.markdown('### 🧾 Climate receipt')
co2 = rc['co2_kg']
m = st.columns(4)
m[0].metric('Basket footprint', f"{co2['after']:.2f} kg CO2e", f"{-co2['saved']:+.2f} kg", delta_color='inverse')
m[1].metric('Saved', f"{co2['saved_percent']:.1f} %")
m[2].metric('Per year, if bought weekly', f"{co2['saved_per_year_if_weekly']:.0f} kg CO2e")
m[3].metric('Mean environmental score', f"{rc['score_mean']['after']:.1f}",
            f"{rc['score_mean']['after'] - rc['score_mean']['before']:+.1f}")

stage_frame = pd.DataFrame({'Before': [rc['co2_stages_kg'][s]['before'] for s in STAGES],
                            'After': [rc['co2_stages_kg'][s]['after'] for s in STAGES]},
                           index=[s.capitalize() for s in STAGES])
g1, g2 = st.columns((1.2, 1), gap='large')
with g1:
    st.markdown('**Where the kg CO2e come from (life-cycle stage)**')
    st.bar_chart(stage_frame, stack=False, horizontal=True, height=260)
    st.caption('Stages and the basket total are separate Agribalyse category averages, '
               'so the stages do not add up to the total exactly. A blank bar means a '
               'product in the basket has no figure for that stage.')
with g2:
    st.markdown('**Other impacts and cost**')
    other = []
    for label, key, fmt in (('Water use (m³ world-eq.)', 'water_m3', '{:.2f}'),
                            ('Land use (points)', 'land_use_pt', '{:.0f}')):
        b, a = rc[key]['before'], rc[key]['after']
        if b is not None and a is not None:
            other.append((label, fmt.format(b), fmt.format(a)))
    cost = rc['cost_eur']
    if cost['positions_priced_both']:
        other.append((f"Cost of the {cost['positions_priced_both']} of {cost['positions']} positions "
                      'with Open Prices data (EUR)', f"{cost['before']:.2f}", f"{cost['after']:.2f}"))
    for n, label in (('proteins', 'Protein (g)'), ('sugars', 'Sugars (g)'), ('salt', 'Salt (g)')):
        other.append((label, f"{rc['nutrients_g'][n]['before']:.1f}", f"{rc['nutrients_g'][n]['after']:.1f}"))
    st.dataframe(pd.DataFrame(other, columns=('', 'Before', 'After')), hide_index=True, width='stretch')

st.markdown('**Line by line**')
for index, ln in enumerate(rc['lines']):
    with st.container(border=True):
        a, b = ln['before'], ln['after']
        d = ln['co2_kg']['after'] - ln['co2_kg']['before']
        if not ln['changed']:
            st.markdown(f"{'🔒' if ln['locked'] else '✓'} **{a['name']}** — kept · "
                        f"{ln['co2_kg']['before']:.2f} kg CO2e for {ln['position_quantity']:.0f} {ln['unit']}")
            continue
        cols = st.columns((4, 1), vertical_alignment='center')
        cols[0].markdown(
            f"🔁 **{a['name']}** → **{b['name']}** ({b['brands'] or 'no brand'})  \n"
            f"{ln['co2_kg']['before']:.2f} → {ln['co2_kg']['after']:.2f} kg CO2e (**{d:+.2f}**) · "
            f"score {ln['score']['before']:.0f} → {ln['score']['after']:.0f} · "
            f"similarity {ln['similarity']:.2f}  \n"
            f"<small>Agribalyse category: {a['agribalyse_category']} → {b['agribalyse_category']}"
            f"{'' if ln['same_agribalyse_category'] else ' (different category: the saving comes from the product type)'}"
            '</small>', unsafe_allow_html=True)
        if cols[1].button('Not for me', key=f'rej{index}'):
            state.gb_rejected.add((catalog.group_of(a['code']), catalog.group_of(b['code'])))
            st.rerun()

with st.expander('Where these numbers come from and what they cannot tell you'):
    st.markdown(
        '- **kg CO2e** is the Agribalyse value Open Food Facts attaches to each product: a life-cycle '
        'average for its food category, not a measurement of that brand. Two products in the same '
        'Agribalyse category have the same footprint per kg, so most savings come from changing category.\n'
        '- **Water and land use** come from the ADEME Agribalyse synthesis table, joined on the CIQUAL code.\n'
        '- **Prices** are Open Prices shelf prices (mostly France), known for a minority of products.\n'
        '- **Similarity** is the cosine of the frozen multilingual MiniLM encoder on name and ingredients; '
        'it has not been validated by human review outside the breakfast benchmark.\n'
        '- The yearly figure assumes the same basket every week. Nothing here is generated by a language model.')
