"""Small, exhaustive breakfast-basket comparison for the Cycle 1 expo."""
from dataclasses import dataclass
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


ENCODERS = {'frozen': 'frozen_embeddings_manifest.json', 'finetuned': 'finetuned_embeddings_manifest.json'}


class DemoCatalog:
    def __init__(self, encoder: str = 'frozen'):
        rows = pq.read_table(DATA / 'catalog.parquet', filters=[('eligible', '=', True)]).to_pylist()
        products = representatives(rows)
        self.encoder_name = encoder
        manifest = json.loads((DATA / ENCODERS[encoder]).read_text())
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


@dataclass
class Option:
    ids: tuple
    changes: int
    score: float
    totals: dict


def enumerate_options(catalog, ids, amounts, locks, rejected=()):
    choices = []
    for gid, locked in zip(ids, locks):
        swaps = [] if locked else [other for other in catalog.alternatives(gid)
                                   if (gid, other) not in rejected]
        choices.append([gid, *swaps])
    options = []
    for selected in itertools.product(*choices):
        rows = [catalog.rows[i] for i in selected]
        options.append(Option(selected, sum(a != b for a, b in zip(ids, selected)),
                              sum(r['environmental_score'] for r in rows),
                              nutrient_totals(rows, amounts)))
    return options


BOUND_NAMES = ('sugars', 'proteins', 'salt')


def meets_bounds(option, bounds):
    for nutrient, bound in zip(BOUND_NAMES, bounds):
        if bound is None:
            continue
        value = option.totals[nutrient]
        if nutrient == 'proteins' and value < bound - 1e-9:
            return False
        if nutrient != 'proteins' and value > bound + 1e-9:
            return False
    return True


def best_option(options, limit, bounds):
    feasible = (o for o in options if o.changes <= limit and meets_bounds(o, bounds))
    return max(feasible, key=lambda o: (o.score, -o.changes), default=None)


def reachable_bounds(options, limit, bounds):
    """Single-bound changes proven feasible with all other requirements intact."""
    result = {}
    for index, (name, bound) in enumerate(zip(BOUND_NAMES, bounds)):
        if bound is None:
            continue
        reduced = list(bounds)
        reduced[index] = None
        values = [o.totals[name] for o in options if o.changes <= limit and meets_bounds(o, reduced)]
        if values:
            result[name] = max(values) if name == 'proteins' else min(values)
    return result


def compare(catalog, ids, amounts, locks, limit, sugar_cap=None, protein_floor=None, salt_cap=None):
    options = enumerate_options(catalog, ids, amounts, locks)
    best = best_option(options, limit, (sugar_cap, protein_floor, salt_cap))
    return best.ids if best else None


def shop_settings(basket, catalog):
    """Translate a validated basket to breakfast controls, with exact barcode matching."""
    if basket.preferences.dietary:
        raise ValueError('This optimizer cannot enforce the selected dietary preferences.')
    by_code = {row['code']: (gid, row['family']) for gid, row in catalog.rows.items()}
    slots = {}
    for item in basket.items:
        code = item.product.code
        if code not in by_code:
            raise ValueError(f'{item.product.name or code} ({code}) is outside the breakfast comparison catalog.')
        gid, family = by_code[code]
        if family in slots:
            raise ValueError(f'Choose just one product for {FAMILIES[family]}.')
        if not 0 < item.canonical_quantity <= 2000:
            raise ValueError(f'{code}: enter a portion up to 2,000 {item.canonical_unit}.')
        slots[family] = (gid, item.canonical_quantity, item.locked)
    missing = [title for family, title in FAMILIES.items() if family not in slots]
    if missing:
        raise ValueError('Add the missing breakfast items: ' + ', '.join(missing))
    settings = {'limit': min(3, basket.max_substitutions),
                'bound_sugars': basket.constraints.max_total_sugars_g,
                'bound_proteins': basket.constraints.min_total_proteins_g,
                'bound_salt': basket.constraints.max_total_salt_g,
                'keep_original_protein': False, 'rejected_swaps': set()}
    for family, (gid, amount, locked) in slots.items():
        settings.update({f'pick_{family}': gid, family: amount, f'lock_{family}': locked})
    return settings


def nutrient_totals(rows, amounts):
    return {n: sum(r[f'{n}_g_per_100'] * q / 100 for r, q in zip(rows, amounts))
            for n in NUTRIENTS}
