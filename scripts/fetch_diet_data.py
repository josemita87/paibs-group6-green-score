"""Download and pin the datasets behind the weekly meal planner.

Four sources, each written as a small committed extract with a manifest:

``ciqual``: ANSES-CIQUAL 2020 food composition table (Zenodo record 4770202,
CC-BY-4.0), one row per food with the nutrients the planner uses. The raw cell
text is kept (``< 0,3``, ``traces``, ``-``); ``basket/foods.py`` parses it.
Saved as ``data/ciqual_2020.csv`` + ``data/ciqual_manifest.json``.

``poore``: Poore & Nemecek (2018) global mean kg CO2e per kg of 43 commodities, as
published by Our World in Data. Used only as a second, independent footprint to
measure how far two life-cycle databases disagree. ``data/poore_nemecek_ghg.csv``.

``taxonomy``: the Open Food Facts category taxonomy, reduced to the categories
that carry an Agribalyse food code (direct or proxy). It links any priced product
or priced fresh-produce category to an Agribalyse/CIQUAL food.
``data/off_category_agribalyse.json``. The taxonomy is not versioned upstream, so
the manifest records the retrieval date and the hash of the full file.

``prices``: EUR price per kg of every Agribalyse food that Open Prices can price,
from the pinned Open Prices revision already used by ``fetch_impact_data.py``.
Both priced products (quantity recorded in g or ml) and priced categories
(fresh produce sold per kg) count. ``data/food_prices.json``.

``--verify`` needs no network: it checks every committed file against its manifest
and, when the cached Open Prices source and taxonomy are present, rebuilds the
price file and compares.
"""
import argparse
import csv
import datetime
import io
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.fetch_data import write_atomic  # noqa: E402
from scripts.fetch_impact_data import (  # noqa: E402
    PLAUSIBLE_EUR_PER_KG, PRICES_CACHE, PRICES_REVISION, download, dump, regular_price, sha256,
)

DATA = ROOT / 'data'
CACHE = DATA / 'cache'

CIQUAL_RECORD = 'https://zenodo.org/api/records/4770202'
CIQUAL_FILE = 'Table Ciqual 2020_ENG_2020 07 07.xls'
CIQUAL_MD5 = '01427f2973146252758f54d764f85343'
CIQUAL_CSV = DATA / 'ciqual_2020.csv'
CIQUAL_MANIFEST = DATA / 'ciqual_manifest.json'
# output column -> CIQUAL 2020 column
CIQUAL_COLUMNS = {
    'ciqual_code': 'alim_code',
    'name_en': 'alim_nom_eng',
    'group_en': 'alim_grp_nom_eng',
    'subgroup_en': 'alim_ssgrp_nom_eng',
    'subsubgroup_en': 'alim_ssssgrp_nom_eng',
    'energy_kcal': 'Energy, Regulation EU No 1169/2011 (kcal/100g)',
    'water_g': 'Water (g/100g)',
    'protein_g': 'Protein (g/100g)',
    'carbohydrate_g': 'Carbohydrate (g/100g)',
    'fat_g': 'Fat (g/100g)',
    'sugars_g': 'Sugars (g/100g)',
    'fibre_g': 'Fibres (g/100g)',
    'sat_fat_g': 'FA saturated (g/100g)',
    'ala_g': 'FA 18:3 c9,c12,c15 (n-3) (g/100g)',
    'epa_g': 'FA 20:5 5c,8c,11c,14c,17c (n-3) EPA (g/100g)',
    'dha_g': 'FA 22:6 4c,7c,10c,13c,16c,19c (n-3) DHA (g/100g)',
    'salt_g': 'Salt (g/100g)',
    'calcium_mg': 'Calcium (mg/100g)',
    'iron_mg': 'Iron (mg/100g)',
    'iodine_ug': 'Iodine (µg/100g)',
    'magnesium_mg': 'Magnesium (mg/100g)',
    'potassium_mg': 'Potassium (mg/100g)',
    'zinc_mg': 'Zinc (mg/100g)',
    'retinol_ug': 'Retinol (µg/100g)',
    'beta_carotene_ug': 'Beta-carotene (µg/100g)',
    'vitamin_d_ug': 'Vitamin D (µg/100g)',
    'vitamin_e_mg': 'Vitamin E (mg/100g)',
    'vitamin_c_mg': 'Vitamin C (mg/100g)',
    'thiamin_mg': 'Vitamin B1 or Thiamin (mg/100g)',
    'riboflavin_mg': 'Vitamin B2 or Riboflavin (mg/100g)',
    'folate_ug': 'Vitamin B9 or Folate (µg/100g)',
    'vitamin_b12_ug': 'Vitamin B12 (µg/100g)',
}

POORE_URL = ('https://ourworldindata.org/grapher/ghg-per-kg-poore.csv'
             '?v=1&csvType=full&useColumnShortNames=true')
POORE_CSV = DATA / 'poore_nemecek_ghg.csv'
POORE_MANIFEST = DATA / 'poore_nemecek_manifest.json'

TAXONOMY_URL = 'https://static.openfoodfacts.org/data/taxonomies/categories.json'
TAXONOMY_CACHE = CACHE / 'off-categories.json'
TAXONOMY_JSON = DATA / 'off_category_agribalyse.json'
TAXONOMY_MANIFEST = DATA / 'off_category_agribalyse_manifest.json'

FOOD_PRICES = DATA / 'food_prices.json'
FOOD_PRICES_MANIFEST = DATA / 'food_prices_manifest.json'
COUNTRIES = ('FR', 'ES')          # per-country medians kept when enough observations exist
MIN_COUNTRY_OBSERVATIONS = 3


def today() -> str:
    return datetime.date.today().isoformat()


# --------------------------------------------------------------------------- CIQUAL

def fetch_ciqual() -> None:
    import hashlib

    import pandas as pd   # xlrd is needed only here (requirements-data.txt)

    record = json.loads(download(CIQUAL_RECORD))
    entry = next(f for f in record['files'] if f['key'] == CIQUAL_FILE)
    payload = download(entry['links']['self'])
    if hashlib.md5(payload).hexdigest() != CIQUAL_MD5:
        raise SystemExit('CIQUAL file does not match the pinned checksum')
    frame = pd.read_excel(io.BytesIO(payload), dtype=str, engine='xlrd')
    missing = [c for c in CIQUAL_COLUMNS.values() if c not in frame.columns]
    if missing:
        raise SystemExit(f'CIQUAL columns missing: {missing}')
    frame = frame[list(CIQUAL_COLUMNS.values())].rename(columns={v: k for k, v in CIQUAL_COLUMNS.items()})
    frame = frame.fillna('').map(lambda s: s.strip())
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False, lineterminator='\n')
    out = buffer.getvalue().encode()
    write_atomic(CIQUAL_CSV, out)
    write_atomic(CIQUAL_MANIFEST, dump({
        'source': 'ANSES-CIQUAL French food composition table 2020 (English edition)',
        'url': entry['links']['self'],
        'record': CIQUAL_RECORD,
        'source_md5': CIQUAL_MD5,
        'licence': record['metadata'].get('license', {}).get('id'),
        'rows': len(frame),
        'columns': CIQUAL_COLUMNS,
        'file': CIQUAL_CSV.name,
        'file_sha256': sha256(out),
        'value_note': ('Cell text as published, per 100 g of edible part: decimal comma, '
                       '"< x" for below the limit of quantification, "traces", "-" for missing.'),
    }))
    print(f'{len(frame)} CIQUAL foods saved to {CIQUAL_CSV.relative_to(ROOT)}')


# --------------------------------------------------------------------------- Poore & Nemecek

def fetch_poore() -> None:
    payload = download(POORE_URL).decode('utf-8-sig').replace('\r\n', '\n').encode()
    rows = list(csv.DictReader(io.StringIO(payload.decode())))
    write_atomic(POORE_CSV, payload)
    write_atomic(POORE_MANIFEST, dump({
        'source': 'Poore & Nemecek (2018), Science 360:987-992, processed by Our World in Data',
        'url': POORE_URL,
        'retrieved': today(),
        'licence': 'CC-BY-4.0 (Our World in Data)',
        'rows': len(rows),
        'file': POORE_CSV.name,
        'file_sha256': sha256(payload),
        'unit_note': 'Global mean kg CO2e per kg of food product, farm to retail, 2010 reference year.',
    }))
    print(f'{len(rows)} Poore & Nemecek commodities saved to {POORE_CSV.relative_to(ROOT)}')


# --------------------------------------------------------------------------- taxonomy

def reduce_taxonomy(full: dict) -> dict:
    """Category tag -> {code, proxy} for categories with an Agribalyse food code."""
    out = {}
    for tag, entry in sorted(full.items()):
        for key, proxy in (('agribalyse_food_code', False), ('agribalyse_proxy_food_code', True)):
            code = (entry.get(key) or {}).get('en')
            if code:
                out[tag] = {'code': code, 'proxy': proxy}
                break
    return out


def fetch_taxonomy() -> None:
    raw = download(TAXONOMY_URL)
    CACHE.mkdir(parents=True, exist_ok=True)
    write_atomic(TAXONOMY_CACHE, raw)
    reduced = reduce_taxonomy(json.loads(raw))
    payload = dump(reduced)
    write_atomic(TAXONOMY_JSON, payload)
    write_atomic(TAXONOMY_MANIFEST, dump({
        'source': 'Open Food Facts category taxonomy',
        'url': TAXONOMY_URL,
        'retrieved': today(),
        'source_sha256': sha256(raw),
        'licence': 'ODbL',
        'categories_total': len(json.loads(raw)),
        'categories_with_code': len(reduced),
        'proxy_codes': sum(v['proxy'] for v in reduced.values()),
        'file': TAXONOMY_JSON.name,
        'file_sha256': sha256(payload),
        'rule': 'agribalyse_food_code when present, otherwise agribalyse_proxy_food_code (flagged proxy).',
    }))
    print(f'{len(reduced)} categories with an Agribalyse code saved to {TAXONOMY_JSON.relative_to(ROOT)}')


# --------------------------------------------------------------------------- prices

def food_code_of(row, mapping) -> tuple:
    """Agribalyse code of a price row, the category that gave it and whether it is a proxy.

    A priced category uses its own tag. A priced product uses the most specific of
    its category tags (the last in Open Food Facts order) that carries a code.
    """
    if row['type'] == 'CATEGORY':
        tags = [row['category_tag']] if row['category_tag'] else []
    else:
        tags = list(reversed(row['product_categories_tags'] or []))
    for tag in tags:
        hit = mapping.get(tag)
        if hit:
            return hit['code'], tag, hit['proxy']
    return None, None, None


def per_kg(row) -> float | None:
    """EUR per kg (or litre) of one price row, None when it cannot be stated per kg."""
    price = regular_price(row)
    if row['type'] == 'CATEGORY':
        return price if row['price_per'] == 'KILOGRAM' else None
    quantity, unit = row['product_product_quantity'], row['product_product_quantity_unit']
    if row['price_per'] is not None or not quantity or quantity <= 0 or unit not in ('g', 'ml'):
        return None
    return price / (quantity / 1000.0)


def build_food_prices(source: Path, mapping: dict) -> tuple[dict, dict]:
    table = pq.read_table(source, columns=[
        'id', 'type', 'price', 'price_is_discounted', 'price_without_discount', 'price_per', 'currency',
        'category_tag', 'product_categories_tags', 'product_product_quantity',
        'product_product_quantity_unit', 'duplicate_of', 'labels_tags', 'product_labels_tags',
        'location_osm_address_country_code', 'date'])
    table = table.filter(pc.equal(table['currency'], 'EUR'))
    counts = Counter(eur_rows=table.num_rows)
    observations = defaultdict(list)
    low, high = PLAUSIBLE_EUR_PER_KG
    for row in sorted(table.to_pylist(), key=lambda r: r['id']):
        if row['duplicate_of'] is not None:
            counts['duplicate'] += 1
            continue
        code, tag, proxy = food_code_of(row, mapping)
        if code is None:
            counts['no_agribalyse_category'] += 1
            continue
        value = per_kg(row)
        if value is None:
            counts['not_per_kg'] += 1
            continue
        if not low <= value <= high:
            counts['implausible'] += 1
            continue
        labels = (row['labels_tags'] or []) + (row['product_labels_tags'] or [])
        observations[code].append({
            'eur_per_kg': value, 'kind': row['type'].lower(), 'proxy': proxy,
            'country': row['location_osm_address_country_code'], 'organic': 'en:organic' in labels,
            'year': row['date'].year if row['date'] else None})
        counts[f'kept_{row["type"].lower()}'] += 1
    prices = {}
    for code, obs in sorted(observations.items()):
        values = [o['eur_per_kg'] for o in obs]
        conventional = [o['eur_per_kg'] for o in obs if not o['organic']]
        entry = {
            'eur_per_kg': round(statistics.median(values), 3),
            'eur_per_kg_conventional': round(statistics.median(conventional), 3) if conventional else None,
            'q25': round(statistics.quantiles(values, n=4)[0], 3) if len(values) >= 4 else None,
            'q75': round(statistics.quantiles(values, n=4)[2], 3) if len(values) >= 4 else None,
            'observations': len(obs),
            'from_categories': sum(o['kind'] == 'category' for o in obs),
            'proxy_share': round(sum(o['proxy'] for o in obs) / len(obs), 3),
            'organic_share': round(sum(o['organic'] for o in obs) / len(obs), 3),
            'by_country': {},
        }
        for country in COUNTRIES:
            local = [o['eur_per_kg'] for o in obs if o['country'] == country]
            if len(local) >= MIN_COUNTRY_OBSERVATIONS:
                entry['by_country'][country] = {'eur_per_kg': round(statistics.median(local), 3),
                                                'observations': len(local)}
        prices[code] = entry
    counts['foods_priced'] = len(prices)
    return prices, dict(sorted(counts.items()))


def fetch_prices() -> None:
    if not PRICES_CACHE.exists():
        raise SystemExit('Run scripts/fetch_impact_data.py prices first to cache the Open Prices source')
    if not TAXONOMY_CACHE.exists():
        fetch_taxonomy()
    mapping = json.loads(TAXONOMY_JSON.read_text())
    prices, counts = build_food_prices(PRICES_CACHE, mapping)
    payload = dump(prices)
    write_atomic(FOOD_PRICES, payload)
    write_atomic(FOOD_PRICES_MANIFEST, dump({
        'source': 'Open Prices (Open Food Facts) on Hugging Face, openfoodfacts/open-prices',
        'revision': PRICES_REVISION,
        'source_sha256': sha256(PRICES_CACHE.read_bytes()),
        'taxonomy_file_sha256': sha256(TAXONOMY_JSON.read_bytes()),
        'licence': 'ODbL',
        'rules': ('EUR rows only, duplicates dropped. Priced categories count when sold per kilogram; '
                  'priced products when their quantity is recorded in g or ml (ml counted as g). '
                  'Regular price before discount when recorded. Each row is linked to an Agribalyse food '
                  'through the Open Food Facts taxonomy (most specific category with a code). '
                  f'Values outside {PLAUSIBLE_EUR_PER_KG} EUR/kg dropped. Median per food; per-country '
                  f'medians for {COUNTRIES} with at least {MIN_COUNTRY_OBSERVATIONS} observations.'),
        **counts,
        'file': FOOD_PRICES.name,
        'file_sha256': sha256(payload),
    }))
    print(f'{counts["foods_priced"]} Agribalyse foods priced '
          f'({counts.get("kept_product", 0)} product and {counts.get("kept_category", 0)} category rows)')


# --------------------------------------------------------------------------- verify

def check(path: Path, manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text())
    if sha256(path.read_bytes()) != manifest['file_sha256']:
        raise SystemExit(f'{path.name} differs from {manifest_path.name}')
    return manifest


def verify() -> None:
    check(CIQUAL_CSV, CIQUAL_MANIFEST)
    check(POORE_CSV, POORE_MANIFEST)
    check(TAXONOMY_JSON, TAXONOMY_MANIFEST)
    manifest = check(FOOD_PRICES, FOOD_PRICES_MANIFEST)
    if manifest['taxonomy_file_sha256'] != sha256(TAXONOMY_JSON.read_bytes()):
        raise SystemExit('food prices were built from another taxonomy extract')
    message = 'CIQUAL, Poore & Nemecek, taxonomy and food prices match their manifests'
    if PRICES_CACHE.exists():
        if sha256(PRICES_CACHE.read_bytes()) != manifest['source_sha256']:
            raise SystemExit('Cached Open Prices source is not the pinned revision')
        prices, _ = build_food_prices(PRICES_CACHE, json.loads(TAXONOMY_JSON.read_text()))
        if dump(prices) != FOOD_PRICES.read_bytes():
            raise SystemExit('food_prices.json differs from a rebuild from the pinned source')
        message += '; food prices rebuilt from the pinned source'
    print(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('what', nargs='?', choices=('ciqual', 'poore', 'taxonomy', 'prices', 'all'),
                        default='all')
    parser.add_argument('--verify', action='store_true', help='Check committed files, no network')
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    steps = {'ciqual': fetch_ciqual, 'poore': fetch_poore, 'taxonomy': fetch_taxonomy,
             'prices': fetch_prices}
    for name, step in steps.items():
        if args.what in (name, 'all'):
            step()


if __name__ == '__main__':
    main()
