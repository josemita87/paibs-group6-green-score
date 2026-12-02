"""Extract the place tags of every catalog product from the verified snapshot.

Writes ``data/product_places.json``: one entry per barcode holding the
``countries_tags`` and ``origins_tags`` recorded by Open Food Facts, plus a
header with the source revision and a count of what resolves to a country.

    python scripts/build_places.py            # write the file
    python scripts/build_places.py --verify   # rebuild in memory and compare

``--verify`` fails when the committed file differs from a rebuild, so the map in
the demo can only show tags that are in the pinned snapshot.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.places import country_of  # noqa: E402
from scripts.build_catalog import load_raw  # noqa: E402

PLACES = ROOT / 'data/product_places.json'
FIELDS = {'countries': 'countries_tags', 'origins': 'origins_tags'}


def build(root: Path = ROOT) -> dict:
    """The place file contents, built from the snapshot rows."""
    rows, sources = load_raw(root)
    products, resolved = {}, {'countries': 0, 'origins': 0}
    for row in rows:
        entry = {}
        for name, field in FIELDS.items():
            tags = [tag for tag in (row.get(field) or []) if isinstance(tag, str)]
            if tags:
                entry[name] = tags
                if any(country_of(tag) for tag in tags):
                    resolved[name] += 1
        if entry:
            products[str(row['code'])] = entry
    return {
        'version': 'places-v1',
        'revision': sources['catalog']['revision'],
        'products_in_snapshot': len(rows),
        'products_with_tags': len(products),
        'products_with_a_resolved_country': resolved,
        'note': ('Tags are copied unchanged. A tag that names a region, a continent '
                 'or free text does not resolve to a country and is counted as '
                 'unresolved where it is shown.'),
        'products': dict(sorted(products.items())),
    }


def text(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + '\n'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--verify', action='store_true',
                        help='compare the committed file with a rebuild and stop')
    args = parser.parse_args(argv)

    rebuilt = text(build())
    if args.verify:
        if not PLACES.exists():
            print(f'{PLACES.name} is missing', file=sys.stderr)
            return 1
        committed = PLACES.read_text()
        if committed != rebuilt:
            print(f'{PLACES.name} differs from a rebuild '
                  f'({hashlib.sha256(committed.encode()).hexdigest()[:12]} against '
                  f'{hashlib.sha256(rebuilt.encode()).hexdigest()[:12]})', file=sys.stderr)
            return 1
        print(f'{PLACES.name} matches a rebuild')
        return 0

    PLACES.write_text(rebuilt)
    payload = json.loads(rebuilt)
    print(f"Wrote {PLACES.name}: {payload['products_with_tags']} products with tags, "
          f"{payload['products_with_a_resolved_country']['countries']} with a resolved selling country, "
          f"{payload['products_with_a_resolved_country']['origins']} with a resolved origin country")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
