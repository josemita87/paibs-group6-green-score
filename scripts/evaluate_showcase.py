"""Validate completed pilot reviews against the frozen blind sheet."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

BENCH = Path(__file__).resolve().parents[1] / 'output/Session2/showcase/benchmark'
LABELS = {'acceptable', 'unacceptable', 'ambiguous'}
DRAFT_MARKS = ('ai', 'draft', 'codex', 'claude', 'gpt', 'model')


def read(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def validate(rows, blind):
    expected = {r['review_id']: r for r in blind}
    labels = {}
    for row in rows:
        if missing := {'review_id', 'label', 'reason'} - row.keys():
            raise ValueError(f'Review sheet is missing columns: {sorted(missing)}')
        key = row['review_id']
        if key in labels or key not in expected:
            raise ValueError(f'Duplicate or unknown ID: {key}')
        for field in expected[key].keys() - {'label', 'reason'}:
            if field not in row:
                raise ValueError(f'Review sheet is missing column {field!r}')
            if row[field] != expected[key][field]:
                raise ValueError(f'Changed {field} for {key}')
        if row['label'] not in LABELS or not (row['reason'] or '').strip():
            raise ValueError(f'Missing reason or invalid label for {key}')
        labels[key] = row['label']
    if missing := expected.keys() - labels.keys():
        raise ValueError(f'Missing {len(missing)} review IDs')
    return labels


def reviewers(rows):
    """Distinct nonempty reviewer names of a sheet, sorted. Empty when unrecorded."""
    return sorted({(row.get('reviewer') or '').strip() for row in rows} - {''})


def independent_human_review(names):
    """False when a reviewer name marks the sheet as a model draft.

    Marks match whole words, so a person called Raissa or Mikail is not read as
    a model. A sheet that records no reviewer is also false: provenance is
    unknown, and an unattributed number must not be read as a human result.
    """
    if not names:
        return False
    return not any(set(re.findall(r'[a-z0-9]+', name.lower())) & set(DRAFT_MARKS)
                   for name in names)


def score(predictions, labels):
    results = {}
    seen = set()
    for row in predictions:
        method = row['method']
        key = (method, row['original'])
        if key in seen:
            raise ValueError(f'Duplicate prediction: {key}')
        seen.add(key)
        counts = results.setdefault(method, dict(requests=0, abstentions=0, successes=0))
        counts['requests'] += 1
        if not row['candidate']:
            counts['abstentions'] += 1
            continue
        if row['review_id'] not in labels:
            raise ValueError(f"Prediction names an unreviewed pair: {row['review_id']}")
        if (labels[row['review_id']] == 'acceptable'
                and float(row['score_after']) > float(row['score_before'])
                and float(row['protein_after']) >= float(row['protein_before'])):
            counts['successes'] += 1
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review', type=Path)
    args = parser.parse_args()
    rows = read(args.review)
    labels = validate(rows, read(BENCH / 'blind_review.csv'))
    names = reviewers(rows)
    print(json.dumps({'labels': dict(Counter(labels.values())),
                      'reviewers': names,
                      'independent_human_review': independent_human_review(names),
                      'methods': score(read(BENCH / 'predictions.csv'), labels)}, indent=2))
