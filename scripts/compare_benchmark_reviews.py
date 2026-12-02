"""Compare two completed CSV reviews before adjudication."""
import argparse
import json
from pathlib import Path

from scripts.evaluate_showcase import BENCH, LABELS, read, validate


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
