"""Compare two completed CSV reviews before adjudication."""
import argparse
import json
from pathlib import Path

from scripts.evaluate_showcase import BENCH, LABELS, read, validate


def cohen_kappa(matrix, total):
    """Agreement above what the two label mixes would produce by chance.

    Returns 0.0 for no pairs and 1.0 when chance agreement is already complete.
    47 of the 54 draft labels are ``acceptable``, so raw agreement reads high
    whatever the reviewers decide; kappa removes that part.
    """
    if total == 0:
        return 0.0
    observed = sum(matrix[label][label] for label in LABELS) / total
    rows = {a: sum(matrix[a].values()) for a in LABELS}
    columns = {b: sum(matrix[a][b] for a in LABELS) for b in LABELS}
    expected = sum(rows[label] * columns[label] for label in LABELS) / (total * total)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def agreement(first, second, blind):
    left = validate(first, blind)
    right = validate(second, blind)
    matrix = {a: {b: 0 for b in sorted(LABELS)} for a in sorted(LABELS)}
    conflicts = []
    for key in sorted(left):
        a, b = left[key], right[key]
        matrix[a][b] += 1
        if a != b:
            conflicts.append({'review_id': key, 'first': a, 'second': b})
    return {'pairs': len(left), 'agree': len(left) - len(conflicts),
            'cohen_kappa': round(cohen_kappa(matrix, len(left)), 4),
            'first_by_second': matrix, 'disagreements': conflicts}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    args = parser.parse_args()
    if args.first.samefile(args.second):
        parser.error('Supply two separately completed sheets.')
    print(json.dumps(agreement(read(args.first), read(args.second),
                               read(BENCH / 'blind_review.csv')), indent=2))
