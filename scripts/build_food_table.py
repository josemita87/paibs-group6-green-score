"""Build the generic food table of the meal planner.

Inputs, all committed and checked against their manifests: the Agribalyse synthesis
table, the CIQUAL 2020 extract, the Poore & Nemecek commodity means, the food price
file and the general catalog (for packaged products that map to each food).

Writes ``data/foods.parquet`` and ``data/foods_report.json``. ``--verify`` rebuilds
both in memory and compares them with the committed files. The rules live in
``basket/foods.py``; their limits are discussed in ``docs/MEAL_PLANNER.md``.
"""
import argparse
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.foods import FOODS, NUTRIENTS, ROLES, build_foods  # noqa: E402
from scripts.fetch_data import write_atomic  # noqa: E402

REPORT = ROOT / 'data/foods_report.json'
VERSION = 'foods-v1'


def table_bytes(foods: list[dict]) -> bytes:
    table = pa.Table.from_pylist(foods)
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression='zstd')
    return buffer.getvalue()


def content_sha(foods: list[dict]) -> str:
    foods = pa.Table.from_pylist(foods).to_pylist()     # the same types as a stored row
    return hashlib.sha256(json.dumps(foods, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def report(foods: list[dict], meta: dict) -> dict:
    roles = Counter(role for f in foods for role, *_ in json.loads(f['roles_json']))
    imputed = Counter(n for f in foods for n in json.loads(f['imputed_nutrients']))
    return {
        'version': VERSION,
        'rows': len(foods),
        'content_sha256': content_sha(foods),
        'counts': meta['counts'],
        'foods_by_role': {r: roles.get(r, 0) for r in ROLES},
        'price_source': dict(Counter(f['price_source'] or 'none' for f in foods).most_common()),
        'spanish_price': sum(f['eur_per_kg_es'] is not None for f in foods),
        'eat_lancet_group': dict(Counter(f['eat_group'] or 'none' for f in foods).most_common()),
        'diet': {k: sum(f[f'is_{k}'] for f in foods) for k in ('meat', 'red_meat', 'fish', 'egg', 'dairy', 'honey')},
        'imputed_nutrient_values': {n: imputed.get(n, 0) for n in NUTRIENTS},
        'foods_with_packaged_products': sum(f['products_available'] > 0 for f in foods),
        'database_disagreement': meta['database_disagreement'],
    }


def dump(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    foods, meta = build_foods()
    rep = report(foods, meta)
    if args.verify:
        committed = json.loads(REPORT.read_text())
        if committed != json.loads(dump(rep)):
            raise SystemExit('foods_report.json differs from a rebuild')
        stored = pq.read_table(FOODS).to_pylist()
        if content_sha(stored) != rep['content_sha256']:
            raise SystemExit('foods.parquet differs from a rebuild')
        print(f'{len(foods)} foods match the committed table and report')
        return
    write_atomic(FOODS, table_bytes(foods))
    write_atomic(REPORT, dump(rep))
    print(f'{len(foods)} foods written to {FOODS.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
