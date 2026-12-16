"""Download and pin the two datasets joined to the general catalog.

``agribalyse``: the ADEME Agribalyse synthesis table (one row per food in the
CIQUAL nomenclature, 16 environmental indicators per kg of product), saved as
``data/agribalyse_synthese.csv`` with ``data/agribalyse_manifest.json``. Licence
Ouverte / Open Licence 2.0.

``prices``: Open Prices (Open Food Facts, ODbL) at a pinned Hugging Face revision.
The 86 MB source stays in ``data/cache/`` (ignored by Git); only the prices of
barcodes in ``data/catalog.parquet`` are kept, in ``data/open_prices.json``, with
``data/open_prices_manifest.json``.

``--verify`` needs no network: it checks both committed files against their
manifests and, when the cached price source is present, rebuilds the price file
from it and compares.
"""
import argparse
import csv
import hashlib
import io
import json
import statistics
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.fetch_data import write_atomic  # noqa: E402

DATA = ROOT / 'data'
AGRIBALYSE_DATASET = 'agribalyse-31-synthese'
AGRIBALYSE_URL = (f'https://data.ademe.fr/data-fair/api/v1/datasets/{AGRIBALYSE_DATASET}'
                  '/lines?size=10000&format=csv')
AGRIBALYSE_META = f'https://data.ademe.fr/data-fair/api/v1/datasets/{AGRIBALYSE_DATASET}'
AGRIBALYSE_CSV = DATA / 'agribalyse_synthese.csv'
AGRIBALYSE_MANIFEST = DATA / 'agribalyse_manifest.json'

PRICES_REVISION = 'ce52f767e6472118c10fc88ca9b4a9c540d1c388'
PRICES_URL = ('https://huggingface.co/datasets/openfoodfacts/open-prices/resolve/'
              f'{PRICES_REVISION}/prices.parquet')
PRICES_CACHE = DATA / 'cache' / f'open-prices-{PRICES_REVISION[:7]}.parquet'
PRICES_JSON = DATA / 'open_prices.json'
PRICES_MANIFEST = DATA / 'open_prices_manifest.json'
CURRENCY = 'EUR'
PLAUSIBLE_EUR_PER_KG = (0.05, 200.0)


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': 'paibs-group6-basket-optimizer'})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def dump(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


# --------------------------------------------------------------------------- Agribalyse

def fetch_agribalyse() -> None:
    payload = download(AGRIBALYSE_URL)
    text = payload.decode('utf-8-sig')
    rows = list(csv.DictReader(io.StringIO(text)))
    meta = json.loads(download(AGRIBALYSE_META))
    normalized = text.replace('\r\n', '\n').encode()
    write_atomic(AGRIBALYSE_CSV, normalized)
    manifest = {
        'source': 'ADEME, AGRIBALYSE - Synthese (data.ademe.fr)',
        'dataset': AGRIBALYSE_DATASET,
        'url': AGRIBALYSE_URL,
        'title': meta.get('title'),
        'data_updated_at': meta.get('dataUpdatedAt'),
        'licence': (meta.get('license') or {}).get('title'),
        'rows': len(rows),
        'columns': list(rows[0].keys()),
        'file': AGRIBALYSE_CSV.name,
        'file_sha256': sha256(normalized),
        'unit_note': 'Every indicator is per kg of product as sold; climate change in kg CO2e/kg.',
    }
    write_atomic(AGRIBALYSE_MANIFEST, dump(manifest))
    print(f'{len(rows)} Agribalyse foods saved to {AGRIBALYSE_CSV.relative_to(ROOT)}')


# --------------------------------------------------------------------------- Open Prices

def regular_price(row) -> float:
    if row['price_is_discounted'] and row['price_without_discount'] is not None:
        return float(row['price_without_discount'])
    return float(row['price'])


def build_prices(source: Path) -> tuple[dict, dict]:
    """Price per kg (or litre) of each catalog barcode, from regular EUR shelf prices."""
    catalog = pq.read_table(DATA / 'catalog.parquet',
                            columns=['code', 'product_quantity', 'comparison_unit']).to_pylist()
    size = {r['code']: (r['product_quantity'], r['comparison_unit']) for r in catalog}
    table = pq.read_table(source, columns=[
        'id', 'product_code', 'price', 'price_is_discounted', 'price_without_discount', 'price_per',
        'currency', 'date', 'location_osm_address_country_code', 'duplicate_of', 'type'])
    table = table.filter(pc.is_in(table['product_code'], value_set=pa.array(sorted(size))))
    counts = {'matched_rows': table.num_rows, 'other_currency': 0, 'duplicate': 0,
              'per_unit_or_kg_basis': 0, 'no_recorded_quantity': 0, 'implausible': 0}
    observations = defaultdict(list)
    for row in sorted(table.to_pylist(), key=lambda r: r['id']):
        quantity, unit = size[row['product_code']]
        if row['currency'] != CURRENCY:
            counts['other_currency'] += 1
        elif row['duplicate_of'] is not None:
            counts['duplicate'] += 1
        elif row['price_per'] is not None or row['type'] != 'PRODUCT':
            counts['per_unit_or_kg_basis'] += 1
        elif not quantity or quantity <= 0 or unit not in ('g', 'ml'):
            counts['no_recorded_quantity'] += 1
        else:
            per_kg = regular_price(row) / (quantity / 1000.0)
            low, high = PLAUSIBLE_EUR_PER_KG
            if not low <= per_kg <= high:
                counts['implausible'] += 1
                continue
            observations[row['product_code']].append(
                (round(per_kg, 4), row['date'].isoformat(), row['location_osm_address_country_code']))
    prices = {}
    for code, values in sorted(observations.items()):
        per_kg = [value for value, _, _ in values]
        prices[code] = {
            'eur_per_kg': round(statistics.median(per_kg), 4),
            'observations': len(values),
            'first_date': min(date for _, date, _ in values),
            'last_date': max(date for _, date, _ in values),
            'countries': sorted({country for _, _, country in values if country}),
        }
    counts['kept_observations'] = sum(len(v) for v in observations.values())
    counts['barcodes_with_price'] = len(prices)
    return prices, counts


def prices_manifest(payload: bytes, counts: dict, source_sha: str) -> dict:
    return {
        'source': 'Open Prices (Open Food Facts) on Hugging Face, openfoodfacts/open-prices',
        'revision': PRICES_REVISION,
        'url': PRICES_URL,
        'source_sha256': source_sha,
        'licence': 'ODbL',
        'rules': (f'Regular price (pre-discount when recorded) in {CURRENCY} of one product item, '
                  'divided by the quantity recorded in data/catalog.parquet; duplicates, per-kg '
                  f'or per-unit entries and values outside {PLAUSIBLE_EUR_PER_KG} EUR/kg dropped; '
                  'median per barcode. ml counted as g.'),
        **counts,
        'file': PRICES_JSON.name,
        'file_sha256': sha256(payload),
    }


def fetch_prices() -> None:
    if not PRICES_CACHE.exists():
        PRICES_CACHE.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(PRICES_CACHE, download(PRICES_URL))
    prices, counts = build_prices(PRICES_CACHE)
    payload = dump(prices)
    write_atomic(PRICES_JSON, payload)
    write_atomic(PRICES_MANIFEST, dump(prices_manifest(payload, counts, sha256(PRICES_CACHE.read_bytes()))))
    print(f'{counts["barcodes_with_price"]} barcodes priced from {counts["kept_observations"]} observations')


# --------------------------------------------------------------------------- verify

def verify() -> None:
    manifest = json.loads(AGRIBALYSE_MANIFEST.read_text())
    if sha256(AGRIBALYSE_CSV.read_bytes()) != manifest['file_sha256']:
        raise SystemExit('Agribalyse table differs from its manifest')
    manifest = json.loads(PRICES_MANIFEST.read_text())
    payload = PRICES_JSON.read_bytes()
    if sha256(payload) != manifest['file_sha256']:
        raise SystemExit('Open Prices file differs from its manifest')
    message = 'Agribalyse table and Open Prices file match their manifests'
    if PRICES_CACHE.exists():
        if sha256(PRICES_CACHE.read_bytes()) != manifest['source_sha256']:
            raise SystemExit('Cached Open Prices source is not the pinned revision')
        prices, _ = build_prices(PRICES_CACHE)
        if dump(prices) != payload:
            raise SystemExit('Open Prices file differs from a rebuild from the pinned source')
        message += '; prices rebuilt from the pinned source'
    print(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('what', nargs='?', choices=('agribalyse', 'prices', 'all'), default='all')
    parser.add_argument('--verify', action='store_true', help='Check committed files, no network')
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    if args.what in ('agribalyse', 'all'):
        fetch_agribalyse()
    if args.what in ('prices', 'all'):
        fetch_prices()


if __name__ == '__main__':
    main()
