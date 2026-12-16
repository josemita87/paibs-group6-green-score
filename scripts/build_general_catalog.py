"""Build the general catalog: usable product groups of every aisle, with impacts and prices.

Inputs, all committed and checked: the comparable catalog (``data/catalog.parquet``,
step 3), the raw snapshots for the Agribalyse block Open Food Facts attaches to a
product, the frozen partitions (held-out groups are left out), the ADEME Agribalyse
synthesis table and the Open Prices extract (``scripts/fetch_impact_data.py``).

Writes ``data/general_catalog.parquet`` and ``data/general_catalog_report.json``.
``--verify`` rebuilds the rows in memory and compares them with the committed files.
See ``basket/general.py`` for the rules and ``docs/GENERAL.md`` for their limits.
"""
import argparse
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.general import (  # noqa: E402
    AISLE_DEPARTMENT, AISLES, CATALOG, MIN_GROUPS_PER_AISLE, NUTRIENTS, STAGES, aisle_of,
)
from scripts.build_catalog import content_sha256, load_raw  # noqa: E402
from scripts.build_pairs import load_inputs  # noqa: E402
from scripts.fetch_data import write_atomic  # noqa: E402
from scripts.fetch_impact_data import AGRIBALYSE_CSV, PRICES_JSON, verify as verify_sources  # noqa: E402

REPORT = ROOT / 'data/general_catalog_report.json'
VERSION = 'general-catalog-v1'
DISPLAY_NUTRIENTS = ('energy_kcal', 'fat', 'saturated_fat', 'carbohydrates', 'sugars', 'fiber',
                     'proteins', 'salt')
ADEME_COLUMNS = {  # output column -> ADEME column; every value is per kg of product
    'co2_ademe_kg_per_kg': 'Changement climatique',
    'ef_score_mpt_per_kg': 'Score unique EF',
    'water_m3_per_kg': 'Épuisement des ressources eau',
    'land_use_pt_per_kg': 'Utilisation du sol',
}
AGREEMENT_TOLERANCE = 0.005  # kg CO2e/kg


def agribalyse_blocks():
    """Barcode -> the Agribalyse block OFF attaches to the product's environmental score."""
    rows, sources = load_raw(ROOT)
    blocks = {}
    for row in rows:
        data = row.get('environmental_score_data')
        if isinstance(data, str):
            data = json.loads(data)
        block = (data or {}).get('agribalyse') or {}
        if block.get('co2_total') is not None:
            blocks[row['code']] = block
    return blocks, sources


def ademe_table():
    with AGRIBALYSE_CSV.open(encoding='utf-8') as handle:
        return {row['Code CIQUAL']: row for row in csv.DictReader(handle)}


def ademe_row(code, table):
    """Exact CIQUAL match, then the code before an OFF variant suffix such as ``_1``."""
    code = str(code or '')
    if code in table:
        return table[code], 'exact'
    base = code.split('_')[0]
    if base and base in table:
        return table[base], 'variant_suffix'
    return None, 'unmatched'


def usable(row, block):
    return (row['name'] and row['ingredients_text'] and row['environmental_score'] is not None
            and row['comparison_unit'] in ('g', 'ml') and row['agribalyse_version']
            and block is not None
            and all(row[f'{n}_g_per_100'] is not None for n in NUTRIENTS))


def build():
    catalog, catalog_digest, partitions = load_inputs()
    held_out = {gid for unit in partitions['units'] if unit['partition'] != 'train'
                for gid in unit['group_ids']}
    blocks, sources = agribalyse_blocks()
    table = ademe_table()
    prices = json.loads(PRICES_JSON.read_text())
    exclusions = Counter()
    groups = defaultdict(list)
    for row in sorted(catalog, key=lambda r: r['code']):
        block = blocks.get(row['code'])
        if not usable(row, block):
            exclusions['incomplete_data'] += 1
            continue
        if row['group_id'] in held_out:
            exclusions['held_out_partition'] += 1
            continue
        aisle = aisle_of(row['categories_tags'])
        if aisle is None:
            exclusions['no_aisle'] += 1
            continue
        groups[row['group_id']].append((row, block, aisle))

    cells = Counter((members[0][2], members[0][0]['comparison_unit']) for members in groups.values())
    kept_cells = {cell for cell, count in cells.items() if count >= MIN_GROUPS_PER_AISLE}
    records, joins, agreement = [], Counter(), []
    for gid, members in sorted(groups.items()):
        row, block, aisle = members[0]
        if (aisle, row['comparison_unit']) not in kept_cells:
            exclusions['aisle_unit_below_minimum'] += 1
            continue
        ademe, how = ademe_row(block.get('code'), table)
        joins[how] += 1
        record = {
            'group_id': gid, 'code': row['code'], 'codes': [m[0]['code'] for m in members],
            'name': row['name'], 'brands': row['brands'], 'family': row['family'],
            'aisle': aisle, 'department': AISLE_DEPARTMENT[aisle],
            'comparison_unit': row['comparison_unit'], 'product_quantity': row['product_quantity'],
            'ingredients_text': row['ingredients_text'], 'allergens_tags': row['allergens_tags'],
            'labels_tags': row['labels_tags'],
            'environmental_score': row['environmental_score'],
            'environmental_grade': row['environmental_grade'],
            'agribalyse_version': row['agribalyse_version'],
            'environmental_missing_key_data': row['environmental_missing_key_data'],
            'agribalyse_code': str(block.get('code') or ''),
            'agribalyse_name_en': block.get('name_en'),
            'co2_kg_per_kg': float(block['co2_total']),
            'ademe_join': how,
        }
        for nutrient in DISPLAY_NUTRIENTS:
            column = f'{nutrient}_per_100' if nutrient == 'energy_kcal' else f'{nutrient}_g_per_100'
            record[column] = row[column]
        for stage in STAGES:
            value = block.get(f'co2_{stage}')
            record[f'co2_{stage}_kg_per_kg'] = float(value) if value is not None else None
        for column, source in ADEME_COLUMNS.items():
            record[column] = float(ademe[source]) if ademe and ademe[source] not in ('', None) else None
        if record['co2_ademe_kg_per_kg'] is not None:
            agreement.append((row['agribalyse_version'],
                              abs(record['co2_ademe_kg_per_kg'] - record['co2_kg_per_kg'])))
        observed = [prices[m[0]['code']] for m in members if m[0]['code'] in prices]
        if observed:
            values = [p['eur_per_kg'] for p in observed]
            record['eur_per_kg'] = round(statistics.median(values), 4)
            record['price_observations'] = sum(p['observations'] for p in observed)
            record['price_last_date'] = max(p['last_date'] for p in observed)
        else:
            record['eur_per_kg'] = None
            record['price_observations'] = 0
            record['price_last_date'] = None
        records.append(record)

    report = {
        'version': VERSION,
        'catalog_content_sha256': catalog_digest,
        'partitions_version': partitions.get('version'),
        'raw_sources': sources,
        'rows': len(records),
        'content_sha256': content_sha256(records),
        'exclusions_by_row': dict(sorted(exclusions.items())),
        'min_groups_per_aisle_and_unit': MIN_GROUPS_PER_AISLE,
        'cells_dropped': sorted(f'{a}/{u}: {n}' for (a, u), n in cells.items() if (a, u) not in kept_cells),
        'groups_by_aisle': {a: sum(1 for r in records if r['aisle'] == a) for a, *_ in AISLES},
        'groups_by_department': dict(Counter(r['department'] for r in records)),
        'outside_breakfast_families': sum(1 for r in records if r['family'] is None),
        'ademe_join': dict(joins),
        'co2_agreement_off_vs_ademe': {
            version: {'compared': len(d), 'within_tolerance': sum(x <= AGREEMENT_TOLERANCE for x in d),
                      'median_abs_difference': round(statistics.median(d), 4) if d else None}
            for version in sorted({v for v, _ in agreement})
            for d in [[x for v, x in agreement if v == version]]},
        'agreement_tolerance_kg_per_kg': AGREEMENT_TOLERANCE,
        'groups_with_price': sum(1 for r in records if r['eur_per_kg'] is not None),
        'note': ('CO2 is the Agribalyse value OFF attaches to the product (kg CO2e per kg, '
                 'category-level life-cycle average). ADEME columns come from the synthesis table '
                 'joined on the CIQUAL code. ml counted as g.'),
    }
    return records, report


def write(records, report):
    table = pa.Table.from_pylist(records)
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, compression='zstd')
    write_atomic(ROOT / 'data' / CATALOG.name, sink.getvalue().to_pybytes())
    write_atomic(REPORT, (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode())


def verify(records, report):
    verify_sources()
    committed = pq.read_table(ROOT / 'data' / CATALOG.name).to_pylist()
    if content_sha256(committed) != report['content_sha256']:
        raise SystemExit('Committed general catalog differs from a rebuild')
    if json.loads(REPORT.read_text()) != json.loads(json.dumps(report, ensure_ascii=False)):
        raise SystemExit('Committed general catalog report differs from a rebuild')
    print(f'{len(records)} general catalog groups match a rebuild')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Compare without writing')
    args = parser.parse_args()
    records, report = build()
    if args.verify:
        verify(records, report)
        return
    write(records, report)
    print(f'{len(records)} groups in {len(report["groups_by_aisle"])} aisles; '
          f'{report["outside_breakfast_families"]} outside the breakfast families; '
          f'{report["groups_with_price"]} with a price')


if __name__ == '__main__':
    main()
