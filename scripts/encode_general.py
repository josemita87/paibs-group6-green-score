"""Encode the general catalog with the same pinned, frozen encoder as step 6.

Writes ``data/general_embeddings.npy`` and its manifest, one int16 unit vector per
group of ``data/general_catalog.parquet`` in barcode order. No weight is updated
and no label is read. ``--verify`` checks the stored file without the encoder.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.embeddings import SCALE, StoredEmbeddings, texts_sha256  # noqa: E402
from basket.general import CATALOG, EMBEDDINGS, EMBEDDINGS_MANIFEST  # noqa: E402
from scripts.encode_frozen import MODEL, REVISION, encode, npy_bytes  # noqa: E402
from scripts.fetch_data import write_atomic  # noqa: E402

VERSION = 'general-embeddings-v1'


def products():
    return {row['group_id']: row for row in pq.read_table(CATALOG).to_pylist()}


def verify(rows):
    manifest = json.loads(EMBEDDINGS_MANIFEST.read_text())
    payload = EMBEDDINGS.read_bytes()
    if hashlib.sha256(payload).hexdigest() != manifest['file_sha256']:
        raise SystemExit('General embeddings differ from their manifest')
    if (manifest['model'], manifest['model_revision']) != (MODEL, REVISION):
        raise SystemExit('General embeddings were produced by another model revision')
    if manifest['texts_sha256'] != texts_sha256(rows):
        raise SystemExit('General embeddings were encoded from different catalog texts')
    stored = StoredEmbeddings(rows, np.load(EMBEDDINGS, allow_pickle=False))
    print(f'{len(stored.row_of)} general embeddings match their manifest and the catalog')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Check the stored file without the encoder')
    args = parser.parse_args()
    rows = products()
    if args.verify:
        verify(rows)
        return
    matrix, facts = encode(rows)
    payload = npy_bytes(matrix)
    manifest = {
        'version': VERSION, 'file': EMBEDDINGS.name,
        'file_sha256': hashlib.sha256(payload).hexdigest(),
        'model': MODEL, 'model_revision': REVISION, 'weights_updated': False, 'device': 'cpu',
        **facts,
        'text': 'cleaned name, a period, then the ingredient text of the group representative',
        'rows': int(matrix.shape[0]), 'dimension': int(matrix.shape[1]), 'dtype': 'int16',
        'scale': SCALE, 'texts_sha256': texts_sha256(rows),
    }
    write_atomic(EMBEDDINGS, payload)
    write_atomic(EMBEDDINGS_MANIFEST, (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode())
    print(f'{manifest["rows"]} groups encoded; {manifest["texts_truncated"]} texts truncated')


if __name__ == '__main__':
    main()
