"""Shop-style basket input flow (pipeline step 1).

Run from the repository root: ``streamlit run app/streamlit_app.py``.
Only input and validation are implemented here; recommendations, nutritional
checks and optimization are later steps. The breakfast optimizer page holds the
restricted three-slot comparison prepared for the expo.
"""
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, Path(__file__).resolve().parent):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import streamlit as st  # noqa: E402
from pydantic import ValidationError  # noqa: E402

import ui  # noqa: E402
from basket.showcase import DemoCatalog, shop_settings
from basket import storefront  # noqa: E402
from basket.catalog import Catalog  # noqa: E402
from basket.general import GeneralCatalog  # noqa: E402
from basket.models import (  # noqa: E402
    PREFERENCE_EVIDENCE, BasketInputError, BasketItem, DietaryPreference, ItemRequest,
    NutritionalConstraints, Preferences, Unit, build_basket, format_errors, to_canonical,
)

NOT_IMPLEMENTED = ('Recommendations, nutritional constraint checks, preference filtering and '
                   'optimization are not implemented. This screen only validates inputs.')
PAGE = ui.PAGE
DEPARTMENTS = ui.DEPARTMENTS
UNITS = [u.value for u in Unit]


@st.cache_resource(show_spinner='Loading the pinned catalog...')
def load_catalog() -> Catalog:
    return Catalog.load(ROOT)


load_products = ui.load_products


@st.cache_resource(show_spinner='Loading the general catalog...')
def load_general() -> GeneralCatalog:
    return GeneralCatalog()


def record_for(code: str, catalog: Catalog) -> dict:
    """Display record; products without a name in the comparable catalog still show."""
    record = load_products().get(code)
    if record is not None:
        return record
    product = catalog.get(code)
    return {'code': code, 'name': (product.name if product and product.name else '(no name in source)'),
            'brands': product.brands if product else None, 'family': None, 'grade': None,
            'environmental_score': None, 'image': None, 'product_quantity': None,
            'comparison_unit': product.catalog_unit if product else None}


# ---------------------------------------------------------------- state and callbacks

def init_state() -> None:
    defaults = {'entries': [], 'selected': None, 'query': None, 'shown': PAGE, 'flash': None,
                'add_errors': [], 'barcode_error': None, 'detail_for': None, 'item_errors': {},
                'dept': 'All', 'opened_from_link': False}
    for name, value in defaults.items():
        st.session_state.setdefault(name, value)


def select(code: str) -> None:
    st.session_state.selected = code
    st.session_state.add_errors = []
    st.session_state.barcode_error = None


def on_barcode() -> None:
    code = st.session_state.barcode.strip()
    st.session_state.barcode_error = None
    if not code:
        return
    catalog = load_catalog()
    if catalog.get(code) is None:
        st.session_state.selected = None
        st.session_state.barcode_error = (
            f'Unknown barcode {code!r}: not in the pinned catalog '
            f'({len(catalog):,} products, revision {catalog.revision[:8]}).')
    else:
        select(code)


def try_add(code: str, quantity: float, unit: str, locked: bool) -> list[str]:
    product = load_catalog().get(code)
    try:
        BasketItem(product=product, quantity=quantity, unit=Unit(unit), locked=locked)
    except ValidationError as exc:
        return format_errors(exc)
    st.session_state.entries.append(ItemRequest(code=code, quantity=quantity, unit=Unit(unit), locked=locked))
    name = record_for(code, load_catalog())['name']
    st.session_state.flash = f'Added {quantity:g} {unit} of {name} to your basket.'
    return []


def add_selected() -> None:
    state = st.session_state
    state.add_errors = try_add(state.selected, state.add_quantity, state.add_unit, state.add_lock)


def quick_add(code: str) -> None:
    quantity, unit = storefront.default_portion(record_for(code, load_catalog()))
    errors = try_add(code, quantity, unit, False)
    if errors:
        select(code)
        st.session_state.add_errors = errors


def remove(index: int) -> None:
    st.session_state.entries.pop(index)
    st.session_state.item_errors = {}


def update_item(index: int, key: str) -> None:
    entry = st.session_state.entries[index]
    errors = dict(st.session_state.item_errors)
    errors.pop(index, None)
    quantity = st.session_state[key]
    try:
        BasketItem(product=load_catalog().get(entry.code), quantity=quantity, unit=entry.unit, locked=entry.locked)
    except ValidationError as exc:
        errors[index] = format_errors(exc)
    else:
        st.session_state.entries[index] = entry.model_copy(update={'quantity': quantity})
    st.session_state.item_errors = errors


def toggle_lock(index: int, key: str) -> None:
    entry = st.session_state.entries[index]
    st.session_state.entries[index] = entry.model_copy(update={'locked': st.session_state[key]})


def set_department(name: str) -> None:
    st.session_state.dept = name
    clear_query()


def clear_query() -> None:
    """A new department or a cleared search is a new screen: close the product panel too."""
    st.session_state.query = None
    st.session_state.shown = PAGE
    st.session_state.selected = None
    st.session_state.add_errors = []


# ---------------------------------------------------------------- layout pieces

def hero() -> None:
    with st.container(key='hero_box'):
        ui.html('<div class="hero"><span class="eyebrow">Expo demo: breakfast</span>'
                '<h1>Make your breakfast basket greener</h1>'
                '<p>Pick a cereal, a plant drink and a yogurt. We look for similar products with a better '
                'published environmental score, within the number of swaps and nutrient limits you set.</p>'
                '<div class="steps"><span><b>1</b>Choose three products</span><span><b>2</b>Set your limits</span>'
                '<span><b>3</b>Compare before and after</span></div><div class="art">🥣</div></div>')
        st.page_link('pages/1_Breakfast_demo.py', label='Open breakfast comparison', icon='➡️')


def nutrient_grid(record: dict) -> str:
    unit = record.get('nutrition_data_per') or '100g'
    unit = '100 ml' if 'ml' in unit else '100 g'
    cells = []
    for field, label, suffix in (('energy_kcal_per_100', 'Energy', 'kcal'), ('fat_g_per_100', 'Fat', 'g'),
                                 ('sugars_g_per_100', 'Sugars', 'g'), ('proteins_g_per_100', 'Protein', 'g'),
                                 ('salt_g_per_100', 'Salt', 'g'), ('fiber_g_per_100', 'Fibre', 'g')):
        value = record.get(field)
        shown = f'{value:.1f} {suffix}' if value is not None else '—'
        cells.append(f'<div><span>{label}</span><b>{shown}</b></div>')
    return (f'<div class="pbrand" style="margin-top:14px">Nutrition per {unit}</div><div class="nut">{"".join(cells)}</div>')


def detail_panel(catalog: Catalog) -> None:
    code = st.session_state.selected
    product = catalog.get(code)
    if product is None:
        return
    record = record_for(code, catalog)
    state = st.session_state
    if state.detail_for != code:
        quantity, unit = storefront.default_portion(record)
        unit = product.catalog_unit or unit
        state.add_quantity = float(quantity)
        state.add_unit = unit if unit in UNITS else 'g'
        state.add_lock = False
        state.detail_for = code
    with st.container(key='detail', border=True):
        image, info = st.columns((1, 1.7), gap='large')
        with image:
            ui.html(ui.img_tag(code, record.get('image'), record.get('family'), record['name'], 'pimg big'))
        with info:
            ui.html(f'<div class="pbrand">{escape(record.get("brands") or "Brand not recorded")}</div>'
                    f'<div class="pname lg">{escape(record["name"])}</div>'
                    f'<div class="pmeta">{ui.eco_badge(record.get("grade"), record.get("environmental_score"))}'
                    f'{ui.family_chip(record.get("family"))}<span class="pack">Barcode {escape(code)}</span></div>'
                    + (nutrient_grid(record) if record.get('family') or record.get('energy_kcal_per_100') is not None else ''))
            qty, unit, lock = st.columns((1.2, 1, 1), vertical_alignment='bottom')
            qty.number_input('Quantity', min_value=0.0, step=10.0, key='add_quantity', format='%g')
            unit.selectbox('Unit', UNITS, key='add_unit',
                           help='Only g, kg, ml and l are supported; the catalog records g or ml.')
            lock.checkbox('Lock item', key='add_lock', help='Locked products are never substituted.')
            add, close = st.columns((2, 1))
            add.button('Add to basket', key='add_to_basket', type='primary', icon='🛒',
                       on_click=add_selected, width='stretch')
            close.button('Close', key='close_detail', on_click=select, args=(None,), width='stretch')
            for message in state.add_errors:
                st.error(message)
            with st.expander('Source data for this product', icon=':material/database:'):
                st.write({
                    'barcode': product.code,
                    'catalog unit basis': product.catalog_unit or 'not recorded in source (compatibility cannot be verified)',
                    'raw 100g value present': {k: ('yes' if v else 'missing')
                                               for k, v in product.nutrient_100g_available.items()},
                    'exported environmental score present': 'yes' if product.environmental_score_available else 'missing',
                    'photo': 'Open Food Facts' if record.get('image') else 'none recorded (illustration shown)',
                })
                st.caption('Presence of a raw value is not a validated or comparable value.')
    if state.pop('scroll_to_detail', False):
        ui.html('<script>setTimeout(()=>document.querySelector(".st-key-detail")?.scrollIntoView({behavior:"smooth",block:"center"}),150)</script>')


def product_grid(rows: list[dict], prefix: str, columns: int = 4) -> None:
    for start in range(0, len(rows), columns):
        cols = st.columns(columns)
        for col, row in zip(cols, rows[start:start + columns]):
            with col, st.container(key=f'card_{prefix}_{row["code"]}', border=True):
                ui.html(ui.product_card(row))
                add, view = st.columns((1.2, 1))
                add.button('Add', key=f'quick_{prefix}_{row["code"]}', type='primary', icon=':material/add:',
                           on_click=quick_add, args=(row['code'],), width='stretch')
                view.button('View', key=f'view_{prefix}_{row["code"]}', on_click=select,
                            args=(row['code'],), width='stretch')


def family_rows(family: str) -> list[dict]:
    rows = [r for r in load_products().values() if r['family'] == family]
    return sorted(rows, key=lambda r: (not r['eligible'], r['image'] is None,
                                       -(r['environmental_score'] or -1), r['name'].casefold()))


def browse(dept: str) -> None:
    query = st.session_state.query
    family = DEPARTMENTS[dept]
    if query:
        rows = storefront.search(query, family=family)
        where = f' in {dept}' if family else ''
        head, clear = st.columns((5, 1), vertical_alignment='bottom')
        with head:
            ui.section(f'Results for “{query}”{where}', f'{len(rows):,} products')
        clear.button('Clear search', on_click=clear_query, width='stretch')
        if not rows:
            st.info(f'No product name, brand or barcode matches {query!r}. Try a shorter word.')
            return
    elif family:
        rows = family_rows(family)
        ui.section(dept, f'{len(rows):,} products, best published environmental score first')
    else:
        for family_id, label in storefront.FAMILY_LABELS.items():
            head, more = st.columns((5, 1), vertical_alignment='bottom')
            with head:
                ui.section(label, 'Best published environmental scores')
            more.button('See all →', key=f'more_{family_id}', on_click=set_department,
                        args=(label,), width='stretch')
            product_grid(family_rows(family_id)[:4], prefix=family_id)
        return
    shown = st.session_state.shown
    product_grid(rows[:shown], prefix='grid')
    if len(rows) > shown:
        if st.button(f'Show more ({len(rows) - shown:,} left)', key='show_more', width='stretch'):
            st.session_state.shown += PAGE
            st.rerun()


def basket_settings() -> tuple[int, Preferences, NutritionalConstraints]:
    with st.expander('Basket settings', icon=':material/tune:'):
        max_substitutions = int(st.number_input('Maximum number of substitutions', min_value=0, value=3,
                                                step=1, key='max_substitutions'))
        st.caption('Dietary preferences and nutrient limits are declared only. Filtering is planned for steps 9–10.')
        dietary = st.multiselect('Dietary preferences', [p.value for p in DietaryPreference],
                                 format_func=lambda v: v.replace('_', ' '), key='dietary',
                                 help='Evidence each would use: ' + '; '.join(
                                     f'{p.value}: {e}' for p, e in PREFERENCE_EVIDENCE.items()))
        values = {}
        for field, text in (('min_total_proteins_g', 'Minimum total proteins (g)'),
                            ('max_total_sugars_g', 'Maximum total sugars (g)'),
                            ('max_total_salt_g', 'Maximum total salt (g)')):
            if st.checkbox(f'Set {text.lower()}', key=f'enable_{field}'):
                values[field] = st.number_input(text, min_value=0.0, value=0.0, step=1.0, key=f'value_{field}')
    return (max_substitutions, Preferences(dietary=[DietaryPreference(v) for v in dietary]),
            NutritionalConstraints(**values))


def basket_panel(catalog: Catalog) -> None:
    entries: list[ItemRequest] = st.session_state.entries
    with st.container(key='basket_panel', border=True):
        ui.html(f'<div class="bk-head"><h3>🛒 Your basket</h3><span class="bk-count">'
                f'{len(entries)} item{"s" if len(entries) != 1 else ""}</span></div>')
        if not entries:
            ui.html('<div class="empty"><div class="e">🧺</div><b>Your basket is empty</b><br>'
                    'Search above or press <b>Add</b> on a product.</div>')
        for index, entry in enumerate(entries):
            record = record_for(entry.code, catalog)
            with st.container(border=True, key=f'item_{index}_{entry.code}'):
                ui.html(f'<div class="bk-item">{ui.img_tag(entry.code, record.get("image"), record.get("family"), record["name"])}'
                        f'<div class="t"><div class="n">{escape(record["name"])}</div>'
                        f'<div class="s">{escape(record.get("brands") or "Brand not recorded")}</div></div></div>')
                qty, drop = st.columns((1.6, 1), vertical_alignment='bottom')
                qty_key = f'qty_{index}_{entry.code}'
                qty.number_input(f'Quantity ({entry.unit.value})', value=float(entry.quantity), min_value=0.0,
                                 step=10.0, key=qty_key, on_change=update_item, args=(index, qty_key), format='%g')
                drop.button('Remove', key=f'remove_{index}_{entry.code}', on_click=remove, args=(index,),
                            icon=':material/delete:', type='tertiary')
                lock_key = f'locked_{index}_{entry.code}'
                st.toggle('Locked (never substitute)' if entry.locked else 'Lock (never substitute)',
                          value=entry.locked, key=lock_key, on_change=toggle_lock, args=(index, lock_key))
                for message in st.session_state.item_errors.get(index, []):
                    st.error(message)
        max_substitutions, preferences, constraints = basket_settings()
        if st.button('Build basket', key='build_basket', type='primary', disabled=not entries,
                     width='stretch'):
            try:
                basket = build_basket(catalog, entries, max_substitutions, preferences, constraints)
            except BasketInputError as exc:
                for message in exc.errors:
                    st.error(message)
            else:
                unverified = [item.product.code for item in basket.items if item.unit_basis == 'unverified']
                if unverified:
                    st.warning('Unit compatibility could not be verified for: ' + ', '.join(unverified)
                               + '. The source records no unit for these products; none was inferred.')
                st.success(f'Basket is valid: {len(basket.items)} item(s), '
                           f'{basket.substitutable_positions} substitutable, '
                           f'up to {basket.effective_max_substitutions} change(s).')
                st.caption('Preferences and nutritional constraints are declared, not checked. ' + NOT_IMPLEMENTED)
                payload = basket.model_dump_json(indent=2)
                st.download_button('Download basket JSON', payload, 'basket.json', 'application/json',
                                   width='stretch')
                with st.expander('Basket JSON', expanded=False):
                    st.json(payload)
        if entries and st.button('Optimize my basket', disabled=bool(st.session_state.item_errors)):
            try:
                basket = build_basket(catalog, entries, max_substitutions, preferences, constraints)
                payload = shop_settings(basket, st.cache_resource(DemoCatalog)())
            except BasketInputError as exc:
                for message in exc.errors:
                    st.error(message)
            except ValueError as exc:
                general = load_general()
                if all(general.group_of(entry.code) is not None for entry in entries):
                    st.session_state.general_import = [
                        (entry.code, to_canonical(entry.quantity, entry.unit)[0], entry.locked)
                        for entry in entries]
                    st.switch_page('pages/2_Any_basket.py')
                st.warning(f'{exc} Some products also lack the data the any-basket optimizer needs.')
            else:
                st.session_state.breakfast_import = payload
                st.switch_page('pages/1_Breakfast_demo.py')
        st.page_link('pages/1_Breakfast_demo.py', label='Try the breakfast optimizer', icon='🥣')
        st.page_link('pages/2_Any_basket.py', label='Optimize a basket from any aisle', icon='🧾')


def main() -> None:
    ui.setup('Basket Optimizer — Shop')
    init_state()
    catalog = load_catalog()
    state = st.session_state
    if 'nav_dept' in state:  # a department chosen in the header of another page
        state.dept = state.pop('nav_dept')
    if 'nav_barcode' in state:  # a barcode typed in the header of another page
        state.barcode = state.pop('nav_barcode')
        on_barcode()
    if not state.opened_from_link and 'barcode' in st.query_params:
        # ?barcode=<code> opens one product, so a phone can follow a printed code.
        # It runs once per session: a visitor who then browses is not pulled back.
        state.opened_from_link = True
        state.barcode = str(st.query_params['barcode']).strip()
        on_barcode()
    dept = ui.header('shop', on_department=clear_query, on_barcode=on_barcode)
    if st.session_state.barcode_error:
        st.error(st.session_state.barcode_error)
    if st.session_state.flash:
        st.toast(st.session_state.flash, icon='✅')
        st.session_state.flash = None

    main_col, side_col = st.columns((3.1, 1.25), gap='large')
    with main_col:
        if st.session_state.selected:
            detail_panel(catalog)
        if not st.session_state.query and dept == 'All':
            hero()
        browse(dept)
    with side_col:
        basket_panel(catalog)
    ui.html('<div class="foot">Prototype for ESADE Perspectives on AI, Group 6. Product data and photos: '
            'Open Food Facts contributors (ODbL; images CC BY-SA). Environmental scores are the published '
            'France-context index and do not measure emissions. Products without a recorded photo show an illustration.</div>')


if __name__ == '__main__':
    main()
