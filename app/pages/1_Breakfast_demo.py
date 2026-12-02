"""Interactive three-family showcase using the pinned catalog and stored encoder."""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from basket.showcase import DemoCatalog, FAMILIES, UNITS, compare, nutrient_totals

st.set_page_config(page_title='Breakfast basket | Group 6', layout='wide')
st.title('Compare a breakfast basket')
st.write('Choose three products and see which swaps raise the published France-context environmental score within your limits.')
catalog = st.cache_resource(DemoCatalog)()
ids, amounts, locks = [], [], []
for column, (family, title), unit, default, portion in zip(
        st.columns(3), FAMILIES.items(), UNITS, (2459, 365, 8649), (40, 200, 125)):
    with column:
        options = sorted((i for i, r in catalog.rows.items() if r['family'] == family),
                         key=lambda i: catalog.rows[i]['name'].casefold())
        def label(i):
            r = catalog.rows[i]
            return f"{r['name']} · {r['brands'] or 'brand unknown'} · {r['code']}"
        ids.append(st.selectbox(title, options, index=options.index(default), format_func=label))
        amounts.append(st.number_input(f'Portion ({unit})', 1, 2000, portion, key=family))
        locks.append(st.checkbox('Keep this product', key='lock_' + family))

limit = st.slider('Maximum swaps', 0, 3, 1)
with st.expander('Whole-basket nutrient limits'):
    bounds = []
    for col, title in zip(st.columns(3), ('Maximum sugars', 'Minimum protein', 'Maximum salt')):
        bounds.append(col.number_input(title + ' (g)', min_value=0., value=None, step=0.1))
    keep_protein = st.checkbox('Keep at least the original basket protein', value=False,
                               help='Uses the current basket total as the protein minimum when none is entered.')
if keep_protein and bounds[1] is None:
    bounds[1] = nutrient_totals([catalog.rows[i] for i in ids], amounts)['proteins']
result = compare(catalog, ids, amounts, locks, limit, *bounds)
if result is None:
    st.warning('No feasible basket among the shortlisted swaps. Check the nutrient limits, locks or change budget.')
else:
    before = [catalog.rows[i] for i in ids]
    after = [catalog.rows[i] for i in result]
    st.subheader('Basket comparison')
    left, right = st.columns(2)
    left.metric('Products changed', f'{sum(i != j for i, j in zip(ids, result))} of 3')
    gain = sum(b['environmental_score'] - a['environmental_score'] for a, b in zip(before, after)) / 3
    right.metric('Mean product score change', f'{gain:+.1f} pts')
    st.table([{'Portion': f'{q} {u}', 'Original': a['name'], 'Selected': b['name'],
               'France score': f"{a['environmental_score']:g} → {b['environmental_score']:g}",
               'Decision': 'Locked' if lock else ('Keep' if a == b else 'Suggested swap')}
              for a, b, q, u, lock in zip(before, after, amounts, UNITS, locks)])
    t0, t1 = nutrient_totals(before, amounts), nutrient_totals(after, amounts)
    st.write(' · '.join(f'{name.title()} {t0[n]:.2f} → {t1[n]:.2f} g'
                        for n, name in [('proteins', 'protein'), ('sugars', 'sugars'), ('salt', 'salt')]))
    with st.expander('Product evidence and source flags'):
        for a, b in zip(before, after):
            for r in ([a] if a == b else [a, b]):
                st.text(f"{r['name']} | {r['brands']} | {r['code']} | Agribalyse {r['agribalyse_version']}")
                st.write(r['ingredients_text'])
                if r['environmental_missing_key_data']:
                    st.warning('Open Food Facts flags missing key environmental data for this score.')
st.caption('Local prototype · Open Food Facts (ODbL). Three nearest frozen MiniLM neighbors per product, same family, unit and Agribalyse version. Only higher-score swaps enter the search. Each product counts equally in the mean; points do not measure emissions.')
st.caption('Format checks are approximate. Taste, allergies, dietary suitability, price and stock require separate evidence. Human substitution validation is pending.')
