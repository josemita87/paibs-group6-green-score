"""A general grocery catalog beyond the three breakfast families (Cycle 1 extension).

The step-3 comparable catalog (``basket/comparable.py``) marks products eligible
only in three breakfast families, and every later pipeline step (pilot, partitions,
pairs, baselines) depends on that choice. This module leaves all of it untouched.
It reads the same ``data/catalog.parquet`` and adds a separate, coarser layer:

- **Aisles.** A product joins the first aisle in :data:`AISLES` whose category
  tags it carries. Aisles are ordered so that a specific use wins over a broad one
  (a yogurt drink before yogurts, yogurts before dairy desserts). An aisle is only
  used with one comparison unit (``g`` or ``ml``) and at least
  :data:`MIN_GROUPS_PER_AISLE` product groups; smaller cells are reported, not used.
- **Usable products** need a name, an ingredient list, protein, sugars and salt
  per 100, a published France-context score, a recorded ``g``/``ml`` unit and an
  Agribalyse match. Plausibility rules are those of step 3.
- **Held-out groups.** Groups that step 5 placed in the calibration, validation or
  test partitions stay out, so that the held-out benchmark never feeds a demo.
- **Environmental data** comes from two sources joined in
  ``scripts/build_general_catalog.py``: the Agribalyse block that Open Food Facts
  attaches to each product (kg CO2e per kg, split by life-cycle stage) and the
  ADEME Agribalyse synthesis table joined on the CIQUAL code (water, land use,
  EF single score). Both are category-level life-cycle averages, not product
  measurements; see ``docs/GENERAL.md``.
- **Prices** come from Open Prices, joined by barcode (``data/open_prices.json``).

The catalog is one row per product group (lowest usable barcode), like step 6.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from basket.embeddings import StoredEmbeddings, texts_sha256

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CATALOG = DATA / 'general_catalog.parquet'
EMBEDDINGS = DATA / 'general_embeddings.npy'
EMBEDDINGS_MANIFEST = DATA / 'general_embeddings_manifest.json'

MIN_GROUPS_PER_AISLE = 10
NEIGHBOURS = 5

# (aisle id, label, department, category tags). The first aisle whose tags a
# product carries wins, so the order runs from specific uses to broad ones.
AISLES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ('meals', 'Ready meals', 'Meals', ('en:meals',)),
    ('yogurt_drinks', 'Yogurt and milk drinks', 'Dairy',
     ('en:yogurt-drinks', 'en:fermented-milk-drinks', 'en:dairy-drinks')),
    ('yogurts', 'Yogurts', 'Dairy', ('en:yogurts',)),
    ('dairy_desserts', 'Dairy desserts', 'Dairy', ('en:dairy-desserts',)),
    ('cheeses', 'Cheeses', 'Dairy', ('en:cheeses',)),
    ('plant_creams', 'Plant-based cooking creams', 'Plant-based',
     ('en:plant-based-creams', 'en:coconut-milks-and-creams')),
    ('plant_drinks', 'Plant drinks', 'Plant-based',
     ('en:plant-based-milk-alternatives', 'en:milk-substitutes')),
    ('breakfast_cereals', 'Breakfast cereals', 'Breakfast', ('en:breakfast-cereals',)),
    ('prepared_meats', 'Ham, sausages and cold cuts', 'Meat and fish', ('en:prepared-meats',)),
    ('meats', 'Meat', 'Meat and fish', ('en:meats',)),
    ('seafood', 'Fish and seafood', 'Meat and fish', ('en:seafood', 'en:fishes')),
    ('legumes', 'Legumes', 'Pantry', ('en:legumes-and-their-products',)),
    ('nuts', 'Nuts and seeds', 'Pantry', ('en:nuts-and-their-products',)),
    ('sauces', 'Sauces and condiments', 'Pantry', ('en:sauces', 'en:condiments')),
    ('sweet_spreads', 'Sweet spreads', 'Pantry', ('en:sweet-spreads',)),
    ('spreads', 'Savoury spreads and dips', 'Pantry', ('en:spreads',)),
    ('breads', 'Bread', 'Bakery and snacks', ('en:breads',)),
    ('biscuits_cakes', 'Biscuits and cakes', 'Bakery and snacks',
     ('en:biscuits-and-cakes', 'en:biscuits', 'en:cakes')),
    ('salty_snacks', 'Salty snacks', 'Bakery and snacks', ('en:salty-snacks', 'en:appetizers')),
    ('sweet_snacks', 'Chocolate and sweets', 'Bakery and snacks',
     ('en:chocolates', 'en:confectioneries', 'en:sweet-snacks')),
    ('juices', 'Juices and fruit drinks', 'Drinks', ('en:fruit-juices', 'en:fruit-based-beverages')),
    ('soft_drinks', 'Soft drinks', 'Drinks', ('en:sweetened-beverages', 'en:sodas', 'en:carbonated-drinks')),
    ('fruits_vegetables', 'Fruit and vegetables', 'Fruit and vegetables',
     ('en:fruits-and-vegetables-based-foods',)),
    ('cereals_pasta', 'Pasta, rice and grains', 'Pantry', ('en:cereals-and-their-products',)),
    ('fats', 'Oils and fats', 'Pantry', ('en:fats',)),
    ('other_drinks', 'Other drinks', 'Drinks', ('en:beverages',)),
)
AISLE_LABELS = {aisle: label for aisle, label, _, _ in AISLES}
AISLE_DEPARTMENT = {aisle: department for aisle, _, department, _ in AISLES}
DEPARTMENTS = tuple(dict.fromkeys(department for _, _, department, _ in AISLES))

NUTRIENTS = ('proteins', 'sugars', 'salt')
STAGES = ('agriculture', 'processing', 'packaging', 'transportation', 'distribution', 'consumption')


def aisle_of(tags) -> str | None:
    """The first aisle whose category tags the product carries, or None."""
    tags = set(tags or ())
    for aisle, _, _, wanted in AISLES:
        if tags.intersection(wanted):
            return aisle
    return None


def kg(quantity: float) -> float:
    """Kilograms in a portion of ``quantity`` g or ml (1 ml counted as 1 g)."""
    return quantity / 1000.0


class GeneralCatalog:
    """Usable product groups of every aisle, with stored embeddings for retrieval."""

    def __init__(self, root: Path = ROOT):
        rows = pq.read_table(root / 'data' / CATALOG.name).to_pylist()
        self.rows: dict[int, dict] = {row['group_id']: row for row in rows}
        manifest = json.loads((root / 'data' / EMBEDDINGS_MANIFEST.name).read_text())
        matrix_path = root / 'data' / manifest['file']
        if (hashlib.sha256(matrix_path.read_bytes()).hexdigest() != manifest['file_sha256']
                or texts_sha256(self.rows) != manifest['texts_sha256']):
            raise ValueError('General catalog and stored embeddings do not match their manifest.')
        self.encoder = StoredEmbeddings(self.rows, np.load(matrix_path, allow_pickle=False))
        self.by_code: dict[str, int] = {}
        for gid, row in self.rows.items():
            for code in row['codes']:
                self.by_code[code] = gid

    def group_of(self, code: str) -> int | None:
        return self.by_code.get(code)

    def neighbours(self, gid: int, k: int = NEIGHBOURS) -> list[int]:
        """The ``k`` most similar groups of the same aisle and unit, by frozen cosine."""
        row = self.rows[gid]
        pool = [other for other, r in self.rows.items() if other != gid
                and r['aisle'] == row['aisle'] and r['comparison_unit'] == row['comparison_unit']]
        return sorted(pool, key=lambda other: (-self.encoder.cosine(gid, other),
                                               self.rows[other]['code']))[:k]

    def alternatives(self, gid: int, objective: str = 'score', k: int = NEIGHBOURS) -> list[int]:
        """Neighbours that strictly improve the chosen objective for the same quantity."""
        row = self.rows[gid]
        if objective == 'climate':
            better = lambda r: r['co2_kg_per_kg'] < row['co2_kg_per_kg'] - 1e-9  # noqa: E731
        else:
            better = lambda r: r['environmental_score'] > row['environmental_score']  # noqa: E731
        return [other for other in self.neighbours(gid, k) if better(self.rows[other])]

    def search(self, query: str, aisle: str | None = None, limit: int = 20) -> list[dict]:
        needle = (query or '').casefold().strip()
        hits = []
        for row in self.rows.values():
            if aisle and row['aisle'] != aisle:
                continue
            name = (row['name'] or '').casefold()
            brand = (row['brands'] or '').casefold()
            if not needle or needle in name or needle in brand or row['code'].startswith(needle):
                hits.append((not name.startswith(needle), name, row['code'], row))
        hits.sort(key=lambda hit: hit[:3])
        return [hit[-1] for hit in hits[:limit]]


@lru_cache(maxsize=1)
def load() -> GeneralCatalog:
    return GeneralCatalog()
