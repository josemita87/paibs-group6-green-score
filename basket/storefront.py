"""Display data and type-ahead search for the shop-style interface.

Display fields come from the comparable catalog (``data/catalog.parquet``, one row
per raw product) and photos from ``data/product_images.json``. Nothing here
changes eligibility, scores or basket validation: the input flow still validates
items against the raw catalog through ``basket.catalog`` and ``basket.models``.
"""
import html
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pyarrow.parquet as pq

from basket.images import load_images

ROOT = Path(__file__).resolve().parents[1]
FAMILY_LABELS = {
    'yogurts': 'Yogurts',
    'breakfast_cereals': 'Breakfast cereals',
    'plant_based_milk_alternatives': 'Plant drinks',
}
DISPLAY_COLUMNS = [
    'code', 'name', 'brands', 'family', 'environmental_score', 'environmental_grade',
    'agribalyse_version', 'product_quantity', 'comparison_unit', 'eligible',
    'energy_kcal_per_100', 'fat_g_per_100', 'sugars_g_per_100', 'proteins_g_per_100',
    'salt_g_per_100', 'fiber_g_per_100', 'ingredients_text', 'nutrition_data_per',
]


def fold(text: Optional[str]) -> str:
    """Lower-case, accent-free text for matching ("Yaourt" and "yaourt" match "yao")."""
    text = unicodedata.normalize('NFKD', html.unescape(text or ''))
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).casefold()


def grade_label(grade: Optional[str]) -> Optional[str]:
    if not grade or grade in {'unknown', 'not-applicable'}:
        return None
    return 'A+' if grade == 'a-plus' else grade.upper()


@lru_cache(maxsize=1)
def products() -> dict:
    """Barcode → display record for every catalog product with a name."""
    images = load_images()
    rows = pq.read_table(ROOT / 'data/catalog.parquet', columns=DISPLAY_COLUMNS).to_pylist()
    records = {}
    for row in rows:
        if not row['name']:
            continue
        row['name'] = html.unescape(row['name']).strip()
        row['brands'] = html.unescape(row['brands']).strip() if row['brands'] else None
        row['grade'] = grade_label(row['environmental_grade'])
        row['image'] = images.get(row['code'])
        records[row['code']] = row
    return records


def match_tier(query: str, name: str, brand: str, code: str) -> Optional[int]:
    """0 name starts with the query, 1 a name word does, 2 brand, 3 barcode, 4 anywhere."""
    if name.startswith(query):
        return 0
    if any(word.startswith(query) for word in re.split(r'[^0-9a-z]+', name) if word):
        return 1
    if brand.startswith(query) or any(w.startswith(query) for w in re.split(r'[^0-9a-z]+', brand) if w):
        return 2
    if code.startswith(query):
        return 3
    if query in name or query in brand:
        return 4
    return None


def search(query: str, family: Optional[str] = None, limit: Optional[int] = None) -> list[dict]:
    """Products ranked as the type-ahead box ranks them; the same rule runs in the browser."""
    needle = fold(query).strip()
    if not needle:
        return []
    ranked = []
    for code, row in products().items():
        if family and row['family'] != family:
            continue
        tier = match_tier(needle, fold(row['name']), fold(row['brands']), code)
        if tier is not None:
            ranked.append((tier, row['image'] is None, len(row['name']), fold(row['name']), code))
    ranked.sort()
    return [products()[entry[-1]] for entry in ranked[:limit]]


def search_index(records) -> list[list]:
    """Compact rows for the browser: [id, code, name, brand, family, grade, image stem]."""
    return [[str(key), row['code'], row['name'], row['brands'] or '', row['family'] or '',
             row.get('grade') or grade_label(row.get('environmental_grade')) or '',
             row.get('image') or '']
            for key, row in records]


def default_portion(row: dict) -> tuple[float, str]:
    """Pack size in its recorded unit when plausible, else 100 of the comparison unit."""
    unit = row.get('comparison_unit') or 'g'
    size = row.get('product_quantity')
    if size and 0 < size <= 5000:
        return float(round(size)), unit
    return 100.0, unit
