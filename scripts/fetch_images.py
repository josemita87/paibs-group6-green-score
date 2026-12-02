"""Record one product photo reference per catalog barcode from the pinned OFF revision.

Reads only the ``code`` and ``images`` columns of the row groups that the base
catalog and the family expansion came from, so the references describe the same
snapshot as ``data/catalog.jsonl.gz``. Writes ``data/product_images.json``: a
barcode → image file stem map plus provenance and coverage counts. Image files are
not downloaded; the app links to images.openfoodfacts.org and falls back to a
generated illustration when no image is recorded or the photo cannot be loaded.
"""
import argparse
import gzip
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.images import IMAGES_FILE, choose_image  # noqa: E402
from scripts.fetch_data import write_atomic  # noqa: E402


def catalog_rows():
    rows = {}
    for name in ('catalog.jsonl.gz', 'catalog_expansion.jsonl.gz'):
        for line in gzip.decompress((ROOT / 'data' / name).read_bytes()).splitlines():
            row = json.loads(line)
            rows.setdefault(row['code'], row)
    return rows


def fetch():
    import fsspec
    import pyarrow.parquet as pq

    manifest = json.loads((ROOT / 'data/catalog_manifest.json').read_text())
    rows = catalog_rows()
    wanted = {row['_source_row']: code for code, row in rows.items()}
    images, kinds = {}, Counter()
    with fsspec.open(manifest['download_url'], mode='rb', block_size=1024 * 1024,
                     cache_type='readahead', timeout=120) as handle:
        parquet = pq.ParquetFile(handle, pre_buffer=False)
        if parquet.metadata.num_rows != manifest['population_rows']:
            raise ValueError('Source population differs from the pinned manifest')
        starts, offset = [], 0
        for group in range(parquet.num_row_groups):
            starts.append(offset)
            offset += parquet.metadata.row_group(group).num_rows
        groups = sorted({max(g for g, start in enumerate(starts) if start <= row) for row in wanted})
        for number, group in enumerate(groups, 1):
            batch = parquet.read_row_group(group, columns=['code', 'images']).to_pylist()
            for index, source in enumerate(batch):
                code = wanted.get(starts[group] + index)
                if code is None:
                    continue
                if source['code'] != code:
                    raise ValueError(f'Row {starts[group] + index} is {source["code"]}, expected {code}')
                stem = choose_image(source['images'], rows[code].get('lang'))
                kinds['front' if stem and stem.startswith('front_') else 'raw' if stem else 'none'] += 1
                if stem:
                    images[code] = stem
            print(f'Row group {group} ({number}/{len(groups)}): {len(images)} images so far', flush=True)
    if sum(kinds.values()) != len(rows):
        raise ValueError(f'Found {sum(kinds.values())} of {len(rows)} catalog rows in the source')
    payload = {
        'dataset': manifest['dataset'],
        'revision': manifest['revision'],
        'download_url': manifest['download_url'],
        'retrieved_utc': datetime.now(timezone.utc).isoformat(),
        'image_host': 'https://images.openfoodfacts.org/images/products',
        'rule': ('front image in the product language, else front_en, front_fr, other front_*; '
                 'else the earliest uploaded raw image; sizes 400, 200, full, 100'),
        'products': len(rows),
        'counts': {'selected_front': kinds['front'], 'raw_upload': kinds['raw'],
                   'no_image': kinds['none']},
        'license': 'Images: Creative Commons BY-SA, Open Food Facts contributors',
        'images': dict(sorted(images.items())),
    }
    write_atomic(IMAGES_FILE, (json.dumps(payload, indent=1, ensure_ascii=False) + '\n').encode())
    print(f'Saved {len(images)} image references for {len(rows)} products to '
          f'{IMAGES_FILE.relative_to(ROOT)}: {dict(kinds)}')


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    fetch()
