"""Freeze the Session 2 pilot and prepare anonymized, unscored reviewer sheets."""
import csv
import hashlib
import json
from pathlib import Path
import random
import sys

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from basket.embeddings import StoredEmbeddings, texts_sha256
from basket.pairs import representatives
from basket.showcase import DATA, FAMILIES, UNITS

OUT = ROOT / 'output/Session2/showcase/benchmark'
CONTEXT = ('Serve as cereal with milk.', 'Pour over breakfast cereal.', 'Eat with a spoon at breakfast.')


def write(name, records):
    with (OUT / name).open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261028)
    rows = representatives(pq.read_table(DATA / 'catalog.parquet',
                                         filters=[('eligible', '=', True)]).to_pylist())
    manifest = json.loads((DATA / 'frozen_embeddings_manifest.json').read_text())
    matrix = DATA / manifest['file']
    assert texts_sha256(rows) == manifest['texts_sha256']
    assert hashlib.sha256(matrix.read_bytes()).hexdigest() == manifest['file_sha256']
    encoder = StoredEmbeddings(rows, np.load(matrix, allow_pickle=False))
    units = json.loads((DATA / 'partitions.json').read_text())['units']
    split = {gid: u['unit_id'] for u in units if u['partition'] == 'test' for gid in u['group_ids']}
    runs, reviews = [], {}
    for family, unit, context in zip(FAMILIES, UNITS, CONTEXT):
        pool = sorted(i for i in split if rows[i]['family'] == family and rows[i]['comparison_unit'] == unit)
        # One original per frozen split unit; sample without looking at outcomes.
        reps = {split[i]: i for i in reversed(pool)}
        for original in rng.sample(sorted(reps.values()), 10):
            a = rows[original]
            candidates = [i for i in pool if split[i] != split[original]
                          and rows[i]['environmental_score'] > a['environmental_score']
                          and rows[i]['proteins_g_per_100'] >= a['proteins_g_per_100']]
            for method in ('category_score', 'frozen_cosine'):
                def order(i):
                    value = (rows[i]['environmental_score'] if method == 'category_score'
                             else encoder.cosine(original, i))
                    return -value, rows[i]['code']
                best = min(candidates, key=order) if candidates else None
                b = rows[best] if best is not None else {}
                pair = a['code'] + '/' + b['code'] if b else ''
                if pair:
                    blind = hashlib.sha256(pair.encode()).hexdigest()[:16]
                    reviews[blind] = dict(review_id=blind, context=context, original=a['name'],
                                          original_ingredients=a['ingredients_text'], candidate=b['name'],
                                          candidate_ingredients=b['ingredients_text'], label='', reason='')
                runs.append(dict(family=family, portion='100 ' + unit, original=a['code'], method=method,
                                 candidate=b.get('code',''), review_id=blind if pair else '',
                                 score_before=a['environmental_score'], score_after=b.get('environmental_score',''),
                                 protein_before=a['proteins_g_per_100'], protein_after=b.get('proteins_g_per_100',''),
                                 status='awaiting independent labels' if b else 'abstention'))
    write('predictions.csv', runs)
    write('blind_review.csv', [reviews[k] for k in sorted(reviews)])
    print(f'{len(runs)} method outputs, {len(reviews)} unique pairs for independent review.')


if __name__ == '__main__':
    main()
