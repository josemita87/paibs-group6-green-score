"""Small, exhaustive breakfast-basket comparison for the Cycle 1 expo."""
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from basket.embeddings import StoredEmbeddings, texts_sha256
from basket.formats import format_evidence
from basket.pairs import representatives

DATA = Path(__file__).resolve().parents[1] / 'data'
NUTRIENTS = ('proteins', 'sugars', 'salt')
FAMILIES = {'breakfast_cereals': 'Breakfast cereal', 'plant_based_milk_alternatives': 'Plant drink',
            'yogurts': 'Spoonable yogurt'}
UNITS = ('g', 'ml', 'g')


class DemoCatalog:
    def __init__(self):
        rows = pq.read_table(DATA / 'catalog.parquet', filters=[('eligible', '=', True)]).to_pylist()
        products = representatives(rows)
        manifest = json.loads((DATA / 'frozen_embeddings_manifest.json').read_text())
        matrix = DATA / manifest['file']
        if (hashlib.sha256(matrix.read_bytes()).hexdigest() != manifest['file_sha256']
                or texts_sha256(products) != manifest['texts_sha256']):
            raise ValueError('Catalog and stored embeddings do not match their manifest.')
        self.encoder = StoredEmbeddings(products, np.load(matrix, allow_pickle=False))
        units = json.loads((DATA / 'partitions.json').read_text())['units']
        self.unit = {gid: u['unit_id'] for u in units if u['partition'] == 'train'
                     for gid in u['group_ids']}
        basis = dict(zip(FAMILIES, UNITS))
        self.rows = {gid: r for gid, r in products.items()
                     if gid in self.unit and r['comparison_unit'] == basis[r['family']]
                     and r['agribalyse_version'] and not format_evidence(r)}

    def alternatives(self, gid):
        original = self.rows[gid]
        pool = [i for i, r in self.rows.items() if self.unit[i] != self.unit[gid]
                and r['family'] == original['family']
                and r['agribalyse_version'] == original['agribalyse_version']]
        ranked = sorted(pool, key=lambda i: (-self.encoder.cosine(gid, i), self.rows[i]['code']))
        return [i for i in ranked[:3]
                if self.rows[i]['environmental_score'] > original['environmental_score']]


def compare(catalog, ids, amounts, locks, limit, sugar_cap=None, protein_floor=None, salt_cap=None):
    """Enumerate unchanged plus up to three neighbors per slot; None means infeasible."""
    choices = [[gid] if locked or limit == 0 else [gid, *catalog.alternatives(gid)]
               for gid, locked in zip(ids, locks)]
    best = None
    best_key = None
    for selection in itertools.product(*choices):
        changes = sum(a != b for a, b in zip(ids, selection))
        if changes > limit:
            continue
        rows = [catalog.rows[i] for i in selection]
        totals = nutrient_totals(rows, amounts)
        if sugar_cap is not None and totals['sugars'] > sugar_cap + 1e-9:
            continue
        if protein_floor is not None and totals['proteins'] + 1e-9 < protein_floor:
            continue
        if salt_cap is not None and totals['salt'] > salt_cap + 1e-9:
            continue
        key = (sum(r['environmental_score'] for r in rows), -changes)
        if best_key is None or key > best_key:
            best, best_key = selection, key
    return best


def nutrient_totals(rows, amounts):
    return {n: sum(r[f'{n}_g_per_100'] * q / 100 for r, q in zip(rows, amounts))
            for n in NUTRIENTS}
