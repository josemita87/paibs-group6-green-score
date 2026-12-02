"""Validate completed pilot reviews against the frozen blind sheet."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / 'output/Session2/showcase/benchmark'
LABELS = {'acceptable', 'unacceptable', 'ambiguous'}


def read(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def validate(rows, blind):
    expected = {r['review_id']: r for r in blind}
    labels = {}
    for row in rows:
        key = row['review_id']
        if key in labels or key not in expected:
            raise ValueError(f'Duplicate or unknown ID: {key}')
        for field in expected[key].keys() - {'label', 'reason'}:
            if row[field] != expected[key][field]:
                raise ValueError(f'Changed {field} for {key}')
        if row['label'] not in LABELS or not (row['reason'] or '').strip():
            raise ValueError(f'Missing reason or invalid label for {key}')
        labels[key] = row['label']
    if missing := expected.keys() - labels.keys():
        raise ValueError(f'Missing {len(missing)} review IDs')
    return labels


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review', type=Path)
    args = parser.parse_args()
    labels = validate(read(args.review), read(BENCH / 'blind_review.csv'))
    print(json.dumps(dict(Counter(labels.values())), indent=2))
