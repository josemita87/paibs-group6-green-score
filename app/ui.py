"""Shared look and feel for the Streamlit pages: theme CSS, header, cards, search.

All text placed into HTML is escaped here. Product photos are remote Open Food
Facts URLs recorded in ``data/product_images.json``; a generated illustration
replaces any product without a recorded photo or whose photo fails to load.
"""
import hashlib
import json
import sys
from html import escape
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from basket.images import image_url, placeholder_url  # noqa: E402
from basket import storefront  # noqa: E402
from basket.storefront import FAMILY_LABELS  # noqa: E402

STATIC = Path(__file__).resolve().parent / 'static'
FAMILY_SHORT = {'yogurts': 'Yogurt', 'breakfast_cereals': 'Cereal', 'plant_based_milk_alternatives': 'Plant drink'}
GRADE_CLASS = {'A+': 'ap', 'A': 'a', 'B': 'b', 'C': 'c', 'D': 'd', 'E': 'e', 'F': 'f'}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root {
  --g900:#0b3d2a; --g800:#0d5235; --g700:#0f6b3f; --g600:#12824c; --g100:#dcefe2; --g50:#eef7f1;
  --ink:#17251d; --muted:#5b6b62; --line:#e3e9e4; --bg:#f5f7f4; --card:#ffffff;
  --amber:#f4a40b; --amber50:#fff6e0; --shadow:0 1px 2px rgba(16,40,28,.06),0 4px 16px rgba(16,40,28,.06);
}
.stApp, .stApp :is(p, div, button, input, label, li, h1, h2, h3, h4, textarea, a) {
  font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; }
.stApp [data-testid="stIconMaterial"], .stApp [data-testid="stExpanderIcon"], .stApp .material-symbols-rounded {
  font-family: 'Material Symbols Rounded' !important; }
.stApp { background: var(--bg); }
header[data-testid="stHeader"] { background: transparent; height: 0; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stSidebarNav"] { display: none; }
.block-container, [data-testid="stMainBlockContainer"] { padding-top: 1rem !important; padding-bottom: 3rem; max-width: 1360px; }
h1, h2, h3 { letter-spacing: -.02em; color: var(--ink); }

/* ---------- top bar ---------- */
.st-key-topbar { background: var(--card); border: 1px solid var(--line); border-radius: 18px;
  padding: 14px 18px; box-shadow: var(--shadow); position: relative; z-index: 50; }
.brand { display:flex; align-items:center; gap:12px; text-decoration:none; }
.brand-mark { width:44px; height:44px; border-radius:12px; display:grid; place-items:center;
  background: linear-gradient(135deg, var(--g600), var(--g900)); color:#fff; font-size:24px; flex:none; }
.brand-name { font-weight:800; font-size:19px; color:var(--g900); line-height:1.1; }
.brand-tag { font-size:12.5px; color:var(--muted); }
.st-key-topbar [data-testid="stPageLink"] a { border-radius: 999px; padding: 6px 14px; border:1px solid transparent; }
.st-key-topbar [data-testid="stPageLink"] a:hover { background: var(--g50); }
.st-key-topbar [data-testid="stPageLink"] a[aria-current="page"], .st-key-topbar [data-testid="stPageLink-NavLink"][aria-current="page"] {
  background: var(--g50); border-color: var(--g100); }
.st-key-topbar [data-testid="stPageLink"] p { font-weight:600; color: var(--g900); }
.cart-pill { display:inline-flex; align-items:center; gap:8px; background:var(--g700); color:#fff; font-weight:700;
  padding:8px 14px; border-radius:999px; font-size:14px; white-space:nowrap; }
.cart-pill b { background:#fff; color:var(--g800); border-radius:999px; min-width:22px; text-align:center; padding:0 6px; font-size:12.5px; }

/* ---------- department band ---------- */
.st-key-deptbar { background: var(--g800); border-radius: 14px; padding: 6px 12px; margin-top: 2px; }
.st-key-deptbar [data-testid="stWidgetLabel"] { display:none; }
.st-key-deptbar [data-testid="stButtonGroup"] button { background: transparent; color: #e5f3ea; border: 1px solid transparent;
  border-radius: 999px; font-weight: 600; }
.st-key-deptbar [data-testid="stButtonGroup"] button:hover { background: rgba(255,255,255,.08); color:#fff; }
.st-key-deptbar [data-testid="stButtonGroup"] button[aria-checked="true"],
.st-key-deptbar [data-testid="stButtonGroup"] button[aria-checked="true"]:is(:hover, :focus, :focus-visible, :active) {
  background: #fff !important; color: var(--g900) !important; border-color: #fff !important; }
.st-key-deptbar [data-testid="stButtonGroup"] button p { color: inherit; }
.st-key-deptbar [data-testid="stTextInput"] input { border-radius: 999px; }

/* ---------- hero ---------- */
.hero { position:relative; overflow:hidden; border-radius:20px; padding:30px 34px; color:#fff;
  background: radial-gradient(1200px 300px at 85% -40%, rgba(244,164,11,.35), transparent 60%),
              linear-gradient(120deg, var(--g900) 0%, var(--g700) 55%, var(--g600) 100%); box-shadow: var(--shadow); }
.hero h1 { color:#fff; font-size: 30px; font-weight:800; margin:6px 0 8px; padding:0; line-height:1.15; }
.hero p { color:#d9efe1; font-size:15.5px; max-width: 640px; margin:0; }
.hero .eyebrow { display:inline-block; background: var(--amber); color:#3b2600; font-weight:800; font-size:12px;
  letter-spacing:.06em; text-transform:uppercase; padding:4px 10px; border-radius:999px; }
.st-key-hero_box [data-testid="stPageLink"] a { display:inline-flex; background:var(--amber); border-radius:999px;
  padding:8px 18px; margin-top:4px; box-shadow:var(--shadow); }
.st-key-hero_box [data-testid="stPageLink"] a:hover { background:#e59a06; }
.st-key-hero_box [data-testid="stPageLink"] p { color:#3b2600; font-weight:800; }
.hero .art { position:absolute; right:28px; top:50%; transform:translateY(-50%); font-size:84px; opacity:.95;
  filter: drop-shadow(0 6px 14px rgba(0,0,0,.25)); }
@media (max-width: 900px) { .hero .art { display:none; } .hero { padding:24px; } }
.steps { display:flex; gap:10px; margin-top:16px; flex-wrap:wrap; }
.steps span { background: rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.18); color:#fff; border-radius:999px;
  padding:5px 12px; font-size:13px; font-weight:600; }
.steps b { color: var(--amber); margin-right:6px; }

/* ---------- section headings ---------- */
.sect { display:flex; align-items:baseline; justify-content:space-between; margin: 18px 0 6px; }
.sect h3 { font-size:21px; font-weight:800; margin:0; padding:0; }
.sect span { color: var(--muted); font-size:13.5px; }

/* ---------- bordered containers as cards ---------- */
div[class*="st-key-card_"], div[class*="st-key-slot_"], .st-key-detail, .st-key-basket_panel, div[class*="st-key-kpi_"] {
  background: var(--card); border-radius: 16px !important; box-shadow: var(--shadow); border-color: var(--line) !important; }
div[class*="st-key-card_"] { transition: transform .12s ease, box-shadow .12s ease; }
div[class*="st-key-card_"]:hover { transform: translateY(-2px); box-shadow: 0 2px 4px rgba(16,40,28,.08), 0 10px 26px rgba(16,40,28,.10); }
.st-key-basket_panel { position: sticky; top: 12px; }

/* ---------- product card ---------- */
.pcard .pimg, .pimg { background:#fff; border-radius:12px; aspect-ratio: 1 / 1; display:flex; align-items:center;
  justify-content:center; overflow:hidden; border:1px solid #f0f2f0; }
.pimg img { width:100%; height:100%; object-fit:contain; padding:8px; }
.pimg.big { aspect-ratio: auto; height: 230px; }
.pbrand { font-size:11.5px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; color:var(--muted);
  margin-top:10px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-height:15px; }
.pname { font-size:14.5px; font-weight:650; color:var(--ink); line-height:1.3; margin-top:2px; min-height:38px;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.pname.lg { font-size:22px; font-weight:800; min-height:0; -webkit-line-clamp:3; }
.pmeta { display:flex; gap:6px; align-items:center; flex-wrap:wrap; margin-top:8px; }
.pack { font-size:12.5px; color:var(--muted); }

.eco { display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:800; border-radius:8px;
  padding:3px 8px 3px 3px; background:#f1f4f2; color:var(--ink); white-space:nowrap; }
.eco i { font-style:normal; display:inline-grid; place-items:center; min-width:22px; height:20px; border-radius:6px; color:#fff; padding:0 4px; }
.eco.none { padding:3px 8px; color:var(--muted); font-weight:600; }
.eco i.ap { background:#00703c; } .eco i.a { background:#1e8f4e; } .eco i.b { background:#60ac0e; }
.eco i.c { background:#e3b505; color:#2a2100; } .eco i.d { background:#ee8100; } .eco i.e { background:#e63e11; } .eco i.f { background:#a3220e; }
.chip { display:inline-block; font-size:11.5px; font-weight:700; border-radius:999px; padding:3px 9px; white-space:nowrap; }
.chip.yogurts { background:#fdeef6; color:#9d174d; }
.chip.breakfast_cereals { background:#fff3d6; color:#92400e; }
.chip.plant_based_milk_alternatives { background:#e0f5ee; color:#0f5c4a; }
.chip.other { background:#eef1f4; color:#475569; }
.chip.lock { background:#e8eefc; color:#1e3a8a; }
.chip.swap { background: var(--amber50); color:#7a4b00; }
.chip.keep { background:#eef1f4; color:#334155; }

/* ---------- basket ---------- */
.bk-head { display:flex; align-items:center; justify-content:space-between; }
.bk-head h3 { margin:0; padding:0; font-size:19px; font-weight:800; }
.bk-count { background:var(--g50); color:var(--g800); border-radius:999px; padding:3px 10px; font-weight:700; font-size:13px; }
.bk-item { display:flex; gap:10px; align-items:center; }
.bk-item .pimg { width:52px; min-width:52px; height:52px; border-radius:10px; aspect-ratio:auto; }
.bk-item .pimg img { padding:3px; }
.bk-item .t { min-width:0; }
.bk-item .n { font-weight:650; font-size:13.5px; line-height:1.25; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.bk-item .s { font-size:12px; color:var(--muted); }
.empty { text-align:center; padding:22px 10px; color:var(--muted); }
.empty .e { font-size:40px; }

/* ---------- breakfast slots and results ---------- */
.slot-h { display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; }
.slot-n { width:28px; height:28px; border-radius:50%; background:var(--g700); color:#fff; display:grid; place-items:center; font-weight:800; font-size:13px; }
.swap-row { display:grid; grid-template-columns: 1fr 44px 1fr; gap:10px; align-items:stretch; }
.swap-side { background:#fff; border:1px solid var(--line); border-radius:14px; padding:10px; display:flex; gap:12px; align-items:center; min-width:0; }
.swap-side.after { border-color: var(--g100); background: linear-gradient(0deg, var(--g50), #fff); }
.swap-side.same { opacity:.75; }
.swap-side .pimg { width:76px; min-width:76px; height:76px; aspect-ratio:auto; }
.swap-side .pimg img { padding:4px; }
.swap-side .t { min-width:0; }
.swap-side .lbl { font-size:11px; font-weight:800; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }
.swap-side .n { font-weight:700; font-size:14.5px; line-height:1.25; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.swap-side .b { font-size:12.5px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.arrow { display:grid; place-items:center; font-size:22px; color:var(--g700); font-weight:800; }
.delta { font-weight:800; font-size:12.5px; color:var(--g700); }
.res-h { display:flex; gap:10px; align-items:center; margin: 4px 0 8px; }
.notice { border-radius:14px; padding:14px 16px; background:#fff4e5; border:1px solid #f6d7a7; color:#6b3d00; }
.nut { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-top:12px; }
.nut div { background:var(--bg); border-radius:10px; padding:8px 10px; }
.nut span { display:block; font-size:11.5px; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:.04em; }
.nut b { font-size:15px; }
.foot { color: var(--muted); font-size:12.5px; border-top:1px solid var(--line); margin-top:26px; padding-top:12px; }

[data-testid="stMetric"] { background: var(--card); border:1px solid var(--line); border-radius:14px; padding:12px 16px; box-shadow: var(--shadow); }
[data-testid="stMetricLabel"] p { font-weight:700; color: var(--muted); }
[data-testid="stMetricValue"] { font-weight:800; color: var(--ink); }
.stButton button[kind="primary"] { font-weight:700; border-radius:10px; }
.stButton button[kind="secondary"] { border-radius:10px; }
[data-testid="stExpander"] details { background: var(--card); border-radius:14px; border-color: var(--line); }
</style>
"""


def setup(title: str) -> None:
    st.set_page_config(page_title=title, page_icon='🌿', layout='wide', initial_sidebar_state='collapsed')
    st.html(CSS)


PAGE = 12
DEPARTMENTS = {'All': None, **{label: family for family, label in FAMILY_LABELS.items()}}
DEPARTMENT_TEXT = {'All': '🏠 All', 'Yogurts': '🍦 Yogurts', 'Breakfast cereals': '🌾 Breakfast cereals',
                   'Plant drinks': '🥛 Plant drinks'}


@st.cache_resource(show_spinner='Preparing product photos and search...')
def load_products() -> dict:
    return storefront.products()


@st.cache_data(show_spinner=False)
def shop_index() -> list:
    return storefront.search_index(load_products().items())


def _open_shop() -> None:
    """Ask the next run to switch to the shop; callbacks cannot switch pages themselves."""
    st.session_state.go_to_shop = True


def _department_from_other_page() -> None:
    st.session_state.nav_dept = st.session_state.dept_nav or 'All'
    st.session_state.query = None
    st.session_state.selected = None
    st.session_state.shown = PAGE
    _open_shop()


def _barcode_from_other_page() -> None:
    if st.session_state.barcode_nav.strip():
        st.session_state.nav_barcode = st.session_state.barcode_nav
        _open_shop()


def _search(on_shop: bool) -> None:
    result = typeahead('shop_search', shop_index(), index_key='shop', allow_submit=True, static=True,
                       placeholder='Search products, brands or barcodes')
    if result.selected:
        st.session_state.selected = result.selected
        st.session_state.add_errors = []
        st.session_state.barcode_error = None
        st.session_state.scroll_to_detail = True
    if result.submitted:
        st.session_state.query = result.submitted
        st.session_state.shown = PAGE
        st.session_state.selected = None
    if not on_shop and (result.selected or result.submitted):
        _open_shop()


def header(page: str, on_department=None, on_barcode=None) -> Optional[str]:
    """The same top bar and department band on every page.

    On the shop the band filters the product list. On other pages the search,
    departments and barcode box take the user to the shop with that request.
    Returns the selected department on the shop, otherwise None.
    """
    on_shop = page == 'shop'
    count = len(st.session_state.get('entries', []))
    with st.container(key='topbar'):
        brand, search, links = st.columns((1.2, 2.35, 2.05), vertical_alignment='center')
        brand.html('<div class="brand"><div class="brand-mark">🌿</div><div>'
                   '<div class="brand-name">Basket Optimizer</div>'
                   '<div class="brand-tag">Greener grocery swaps</div></div></div>')
        with search:
            _search(on_shop)
        nav = links.columns((0.8, 1.55, 0.95), vertical_alignment='center', gap='small')
        nav[0].page_link('streamlit_app.py', label='Shop', icon='🛒')
        nav[1].page_link('pages/1_Breakfast_demo.py', label='Breakfast', icon='🥣')
        nav[2].html(f'<span class="cart-pill">Basket <b>{count}</b></span>')
    department = None
    with st.container(key='deptbar'):
        left, right = st.columns((3.2, 1), vertical_alignment='center')
        if on_shop:
            department = left.pills('Departments', list(DEPARTMENTS), key='dept', required=True,
                                    format_func=DEPARTMENT_TEXT.get, on_change=on_department)
            right.text_input('Barcode', key='barcode', placeholder='Have a barcode? Type it + Enter',
                             label_visibility='collapsed', on_change=on_barcode)
        else:
            left.pills('Departments', list(DEPARTMENTS), key='dept_nav', default=None,
                       format_func=DEPARTMENT_TEXT.get, on_change=_department_from_other_page)
            right.text_input('Barcode', key='barcode_nav', placeholder='Have a barcode? Type it + Enter',
                             label_visibility='collapsed', on_change=_barcode_from_other_page)
    if st.session_state.pop('go_to_shop', False):
        st.switch_page('streamlit_app.py')
    return (department or 'All') if on_shop else None


def photo_src(code: str, stem: Optional[str], family: Optional[str], name: str) -> tuple[str, str]:
    fallback = placeholder_url(family, name)
    return image_url(code, stem) or fallback, fallback


def img_tag(code: str, stem: Optional[str], family: Optional[str], name: str, css: str = 'pimg') -> str:
    src, fallback = photo_src(code, stem, family, name)
    return (f'<div class="{css}"><img src="{escape(src)}" alt="{escape(name)}" loading="lazy" '
            f'onerror="this.onerror=null;this.src=\'{escape(fallback)}\'"></div>')


def eco_badge(grade: Optional[str], score: Optional[float] = None) -> str:
    if not grade and score is None:
        return '<span class="eco none">No eco score</span>'
    letter = f'<i class="{GRADE_CLASS.get(grade, "c")}">{escape(grade)}</i>' if grade else ''
    value = f'{score:g}' if score is not None else ''
    return f'<span class="eco" title="Published environmental score (France context)">{letter}{value}</span>'


def family_chip(family: Optional[str]) -> str:
    if not family:
        return '<span class="chip other">Other</span>'
    return f'<span class="chip {family}">{escape(FAMILY_SHORT[family])}</span>'


def product_card(row: dict, extra: str = '') -> str:
    pack = ''
    if row.get('product_quantity') and row.get('comparison_unit'):
        pack = f'<span class="pack">{row["product_quantity"]:g} {row["comparison_unit"]}</span>'
    score = row.get('environmental_score')
    return (f'<div class="pcard">{img_tag(row["code"], row.get("image"), row.get("family"), row["name"])}'
            f'<div class="pbrand">{escape(row.get("brands") or "Brand not recorded")}</div>'
            f'<div class="pname">{escape(row["name"])}</div>'
            f'<div class="pmeta">{eco_badge(row.get("grade"), score)}{family_chip(row.get("family"))}{pack}{extra}</div></div>')


def html(markup: str) -> None:
    st.html(markup, unsafe_allow_javascript=True)


def section(title: str, note: str = '') -> None:
    st.html(f'<div class="sect"><h3>{escape(title)}</h3><span>{escape(note)}</span></div>')


# ---------------------------------------------------------------- type-ahead search

SEARCH_CSS = """
:host { display:block; }
.sb { position:relative; font-family: inherit; }
.field { display:flex; align-items:center; gap:10px; background:#f3f6f4; border:2px solid #e1e8e3; border-radius:999px;
  padding:0 8px 0 16px; height:48px; transition: border-color .12s, background .12s, box-shadow .12s; }
.field:focus-within { background:#fff; border-color:#12824c; box-shadow:0 0 0 4px rgba(18,130,76,.12); }
.field svg { flex:none; color:#5b6b62; }
input { flex:1; border:0; outline:0; background:transparent; font: inherit; font-size:15.5px; color:#17251d; min-width:0; }
input::placeholder { color:#7c8b83; }
input::-webkit-search-cancel-button, input::-webkit-search-decoration { -webkit-appearance:none; display:none; }
.go { border:0; background:#12824c; color:#fff; font: inherit; font-weight:700; font-size:14px; border-radius:999px;
  height:36px; padding:0 16px; cursor:pointer; }
.go:hover { background:#0f6b3f; }
.clear { border:0; background:transparent; color:#7c8b83; font-size:20px; cursor:pointer; padding:0 4px; display:none; }
.sb.has-text .clear { display:block; }
.menu { position:absolute; left:0; right:0; top:54px; background:#fff; border:1px solid #e3e9e4; border-radius:16px;
  box-shadow:0 12px 40px rgba(16,40,28,.18); z-index:9999; overflow:hidden; display:none; max-height:520px; overflow-y:auto; }
.sb.open .menu { display:block; }
.hdr { font-size:11.5px; font-weight:800; letter-spacing:.06em; text-transform:uppercase; color:#5b6b62; padding:12px 16px 6px; }
.opt { display:flex; align-items:center; gap:12px; padding:8px 16px; cursor:pointer; }
.opt.active, .opt:hover { background:#eef7f1; }
.thumb { width:46px; height:46px; flex:none; border-radius:10px; border:1px solid #edf0ee; background:#fff; display:grid;
  place-items:center; overflow:hidden; font-size:22px; }
.thumb img { width:100%; height:100%; object-fit:contain; }
.txt { flex:1; min-width:0; }
.nm { font-size:14.5px; color:#17251d; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.nm mark { background:transparent; color:#0f6b3f; font-weight:800; }
.meta { font-size:12.5px; color:#5b6b62; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }
.fam { font-weight:700; border-radius:999px; padding:1px 7px; margin-right:6px; font-size:11px; }
.fam.yogurts { background:#fdeef6; color:#9d174d; } .fam.breakfast_cereals { background:#fff3d6; color:#92400e; }
.fam.plant_based_milk_alternatives { background:#e0f5ee; color:#0f5c4a; }
.gr { flex:none; min-width:26px; height:22px; padding:0 4px; border-radius:6px; color:#fff; font-weight:800; font-size:12px;
  display:grid; place-items:center; }
.gr.ap { background:#00703c; } .gr.a { background:#1e8f4e; } .gr.b { background:#60ac0e; } .gr.c { background:#e3b505; color:#2a2100; }
.gr.d { background:#ee8100; } .gr.e { background:#e63e11; } .gr.f { background:#a3220e; }
.all { display:block; width:100%; text-align:left; border:0; border-top:1px solid #eef1ef; background:#fafcfb; color:#0f6b3f;
  font: inherit; font-weight:700; font-size:14px; padding:12px 16px; cursor:pointer; }
.all:hover, .all.active { background:#eef7f1; }
.none { padding:18px 16px; color:#5b6b62; font-size:14px; }
"""

SEARCH_JS = r"""
const OFF = 'https://images.openfoodfacts.org/images/products/';
const EMOJI = {yogurts: '🍦', breakfast_cereals: '🌾', plant_based_milk_alternatives: '🥛'};
const FAMILY = {yogurts: 'Yogurt', breakfast_cereals: 'Cereal', plant_based_milk_alternatives: 'Plant drink'};
const GRADE = {'A+': 'ap', A: 'a', B: 'b', C: 'c', D: 'd', E: 'e', F: 'f'};
const cache = (window.__basketSearchCache = window.__basketSearchCache || {});

function folder(code) {
  if (code.length <= 8 || !/^\d+$/.test(code)) return code;
  code = code.padStart(13, '0');
  return `${code.slice(0, 3)}/${code.slice(3, 6)}/${code.slice(6, 9)}/${code.slice(9)}`;
}
const fold = (s) => (s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
const words = (s) => s.split(/[^0-9a-z]+/).filter(Boolean);

function prepare(rows) {
  return rows.map(([id, code, name, brand, family, grade, img]) => {
    const n = fold(name), b = fold(brand);
    return {id, code, name, brand, family, grade, img, n, b, nw: words(n), bw: words(b)};
  });
}

function tier(q, r) {
  if (r.n.startsWith(q)) return 0;
  if (r.nw.some((w) => w.startsWith(q))) return 1;
  if (r.b.startsWith(q) || r.bw.some((w) => w.startsWith(q))) return 2;
  if (r.code.startsWith(q)) return 3;
  if (r.n.includes(q) || r.b.includes(q)) return 4;
  return -1;
}

function rank(rows, q, family) {
  const hits = [];
  for (const r of rows) {
    if (family && r.family !== family) continue;
    const t = tier(q, r);
    if (t >= 0) hits.push([t, r.img ? 0 : 1, r.name.length, r.n, r]);
  }
  hits.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || (a[3] < b[3] ? -1 : a[3] > b[3] ? 1 : 0));
  return hits.map((h) => h[4]);
}

function highlight(el, name, q) {
  const n = fold(name);
  let at = n.startsWith(q) ? 0 : -1;
  if (at < 0) { const m = n.search(new RegExp('(^|[^0-9a-z])' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))); if (m >= 0) at = n[m].match(/[0-9a-z]/) ? m : m + 1; }
  if (at < 0) at = n.indexOf(q);
  if (at < 0 || n.length !== name.length) { el.textContent = name; return; }
  const mark = document.createElement('mark');
  mark.textContent = name.slice(at, at + q.length);
  el.append(name.slice(0, at), mark, name.slice(at + q.length));
}

function thumb(r) {
  const box = document.createElement('div');
  box.className = 'thumb';
  const fallback = () => { box.textContent = EMOJI[r.family] || '🛒'; };
  if (!r.img) { fallback(); return box; }
  const img = document.createElement('img');
  img.loading = 'lazy';
  img.alt = '';
  img.src = `${OFF}${folder(r.code)}/${r.img}.jpg`;
  img.onerror = fallback;
  box.append(img);
  return box;
}

export default function (component) {
  const { parentElement, data } = component;
  let root = parentElement.querySelector('.sb');
  if (!root) {
    root = document.createElement('div');
    root.className = 'sb';
    root.innerHTML = `<div class="field">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        <input type="search" autocomplete="off" spellcheck="false" aria-autocomplete="list" role="combobox">
        <button class="clear" type="button" aria-label="Clear">×</button>
        <button class="go" type="button">Search</button>
      </div><div class="menu" role="listbox"></div>`;
    parentElement.append(root);
    const input = root.querySelector('input');
    const menu = root.querySelector('.menu');
    const state = (root.__state = {active: -1, items: []});

    const close = () => { root.classList.remove('open'); state.active = -1; };
    const choose = (r) => {
      const c = root.__component;
      input.value = c.data.clear_on_select ? '' : r.name;
      root.classList.toggle('has-text', !!input.value);
      close();
      input.blur();
      c.setTriggerValue('selected', r.id);
    };
    const submit = () => {
      const c = root.__component;
      const q = input.value.trim();
      if (!q || !c.data.allow_submit) return;
      close();
      input.blur();
      c.setTriggerValue('submitted', q);
    };
    const paint = () => {
      [...menu.querySelectorAll('.opt, .all')].forEach((el, i) => el.classList.toggle('active', i === state.active));
      const el = menu.querySelectorAll('.opt, .all')[state.active];
      if (el) el.scrollIntoView({block: 'nearest'});
    };
    const render = () => {
      const c = root.__component;
      const q = fold(input.value.trim());
      root.classList.toggle('has-text', !!input.value);
      menu.textContent = '';
      state.active = -1;
      if (!q) { close(); return; }
      const rows = root.__rows;
      if (!rows) { menu.innerHTML = '<div class="none">Loading products…</div>'; root.classList.add('open'); return; }
      const hits = rank(rows, q, c.data.family);
      const shown = hits.slice(0, c.data.limit || 8);
      state.items = shown;
      if (!shown.length) {
        const none = document.createElement('div');
        none.className = 'none';
        none.textContent = `No product name, brand or barcode matches “${input.value.trim()}”.`;
        menu.append(none);
      } else {
        const hdr = document.createElement('div');
        hdr.className = 'hdr';
        hdr.textContent = `${hits.length.toLocaleString()} product${hits.length === 1 ? '' : 's'}`;
        menu.append(hdr);
        for (const r of shown) {
          const opt = document.createElement('div');
          opt.className = 'opt';
          opt.setAttribute('role', 'option');
          const txt = document.createElement('div');
          txt.className = 'txt';
          const nm = document.createElement('div');
          nm.className = 'nm';
          highlight(nm, r.name, q);
          const meta = document.createElement('div');
          meta.className = 'meta';
          if (r.family) { const f = document.createElement('span'); f.className = 'fam ' + r.family; f.textContent = FAMILY[r.family]; meta.append(f); }
          meta.append(r.brand || 'Brand not recorded');
          txt.append(nm, meta);
          opt.append(thumb(r), txt);
          if (r.grade) { const g = document.createElement('span'); g.className = 'gr ' + (GRADE[r.grade] || 'c'); g.textContent = r.grade; g.title = 'Environmental grade'; opt.append(g); }
          opt.addEventListener('mousedown', (e) => e.preventDefault());
          opt.addEventListener('click', () => choose(r));
          menu.append(opt);
        }
        if (c.data.allow_submit && hits.length > shown.length) {
          const all = document.createElement('button');
          all.className = 'all';
          all.type = 'button';
          all.textContent = `See all ${hits.length.toLocaleString()} results for “${input.value.trim()}” →`;
          all.addEventListener('mousedown', (e) => e.preventDefault());
          all.addEventListener('click', submit);
          menu.append(all);
        }
      }
      root.classList.add('open');
    };
    root.__render = render;

    input.addEventListener('input', render);
    input.addEventListener('focus', () => { if (input.value.trim()) render(); });
    input.addEventListener('blur', () => setTimeout(close, 120));
    input.addEventListener('keydown', (e) => {
      const n = menu.querySelectorAll('.opt, .all').length;
      if (e.key === 'ArrowDown' && n) { e.preventDefault(); state.active = (state.active + 1) % n; paint(); }
      else if (e.key === 'ArrowUp' && n) { e.preventDefault(); state.active = (state.active - 1 + n) % n; paint(); }
      else if (e.key === 'Escape') { close(); }
      else if (e.key === 'Enter') {
        e.preventDefault();
        if (state.active >= 0 && state.active < state.items.length) choose(state.items[state.active]);
        else if (state.active === state.items.length) submit();
        else if (root.__component.data.allow_submit) submit();
        else if (state.items.length) choose(state.items[0]);
      }
    });
    root.querySelector('.clear').addEventListener('click', () => { input.value = ''; render(); input.focus(); });
    root.querySelector('.go').addEventListener('click', () => {
      if (root.__component.data.allow_submit) submit(); else { input.focus(); render(); }
    });
  }

  root.__component = component;
  const input = root.querySelector('input');
  input.placeholder = data.placeholder || 'Search products';
  root.querySelector('.go').style.display = data.allow_submit ? '' : 'none';
  if (data.value !== undefined && data.value !== null && document.activeElement !== input && root.__lastValue !== data.value) {
    input.value = data.value;
    root.classList.toggle('has-text', !!input.value);
  }
  root.__lastValue = data.value;

  const source = data.index_url || data.index_key;
  if (root.__source !== source) {
    root.__source = source;
    root.__rows = null;
    if (data.index) {
      cache[source] = prepare(data.index);
      root.__rows = cache[source];
    } else if (cache[source]) {
      root.__rows = cache[source];
    } else {
      fetch(data.index_url).then((r) => r.json()).then((rows) => {
        cache[source] = prepare(rows);
        if (root.__source === source) { root.__rows = cache[source]; if (document.activeElement === input) root.__render(); }
      });
    }
  }
}
"""

_search_component = st.components.v2.component(
    'basket_typeahead', css=SEARCH_CSS, js=SEARCH_JS, isolate_styles=True)


def _static_index(rows: list[list]) -> Optional[str]:
    """Write the index once as a static file when static serving is on; return its URL."""
    try:
        enabled = st.get_option('server.enableStaticServing')
    except Exception:  # pragma: no cover - option missing in other versions
        enabled = False
    if not enabled:
        return None
    payload = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()
    name = f'search-{hashlib.sha256(payload).hexdigest()[:12]}.json'
    target = STATIC / name
    if not target.exists():
        STATIC.mkdir(exist_ok=True)
        for old in STATIC.glob('search-*.json'):
            old.unlink()
        target.write_bytes(payload)
    return f'app/static/{name}'


def typeahead(key: str, rows: Iterable[list], *, index_key: str, placeholder: str,
              family: Optional[str] = None, allow_submit: bool = False, clear_on_select: bool = False,
              limit: int = 8, value: Optional[str] = None, static: bool = False):
    """Search box that filters as the user types. Returns the component result.

    ``result.selected`` holds the chosen row id and ``result.submitted`` the query
    when the user presses Enter or the Search button (only with ``allow_submit``).
    """
    rows = list(rows)
    data = {'placeholder': placeholder, 'family': family, 'allow_submit': allow_submit,
            'clear_on_select': clear_on_select, 'limit': limit, 'value': value, 'index_key': index_key}
    url = _static_index(rows) if static else None
    if url:
        data['index_url'] = url
    else:
        data['index'] = rows
    return _search_component(key=key, data=data, on_selected_change=lambda: None,
                             on_submitted_change=lambda: None)


def family_label(family: Optional[str]) -> str:
    return FAMILY_LABELS.get(family, 'Other')
