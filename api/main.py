"""HTTP API for the Basket Optimizer: search, alternatives and whole-basket optimization.

Run from the repository root::

    python -m pip install -r requirements-app.txt -r requirements-api.txt
    uvicorn api.main:app --reload

Interactive documentation is served at ``/docs``. Every answer is computed from the
committed general catalog (``data/general_catalog.parquet``) and its stored
embeddings; the API calls no external service and no language model.
"""
from __future__ import annotations

import json
import math
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from basket.general import AISLE_DEPARTMENT, AISLE_LABELS, AISLES, ROOT, load
from basket.optimizer import Item, Limits, OBJECTIVES, optimize
from basket.receipt import receipt

app = FastAPI(
    title='Basket Optimizer API',
    version='1.0.0',
    description=('Greener grocery swaps from Open Food Facts, Agribalyse and Open Prices. '
                 'PAIBS Group 6, Hackathon 1.'),
)

PRODUCT_FIELDS = (
    'code', 'name', 'brands', 'aisle', 'department', 'comparison_unit', 'product_quantity',
    'environmental_score', 'environmental_grade', 'agribalyse_version', 'agribalyse_name_en',
    'co2_kg_per_kg', 'water_m3_per_kg', 'land_use_pt_per_kg', 'ef_score_mpt_per_kg',
    'eur_per_kg', 'price_observations', 'energy_kcal_per_100', 'fat_g_per_100', 'sugars_g_per_100',
    'proteins_g_per_100', 'salt_g_per_100', 'fiber_g_per_100', 'ingredients_text',
)


def clean(value):
    """JSON-safe numbers: no NaN or infinity, floats rounded to 4 decimals."""
    if isinstance(value, float):
        return None if not math.isfinite(value) else round(value, 4)
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def product_view(row: dict) -> dict:
    view = {key: row[key] for key in PRODUCT_FIELDS}
    view['aisle_label'] = AISLE_LABELS[row['aisle']]
    return clean(view)


def group_for(code: str) -> int:
    gid = load().group_of(code)
    if gid is None:
        raise HTTPException(404, f'Barcode {code} is not in the general catalog '
                                 '(no usable data, held out for evaluation, or unknown).')
    return gid


class BasketItemIn(BaseModel):
    code: str = Field(description='Barcode of a product in the general catalog')
    quantity: float = Field(gt=0, le=20000, description='Grams or millilitres, in the product unit')
    locked: bool = Field(False, description='Never substitute this position')


class LimitsIn(BaseModel):
    max_changes: int = Field(3, ge=0, le=50)
    max_sugars_g: Optional[float] = Field(None, ge=0)
    min_proteins_g: Optional[float] = Field(None, ge=0)
    max_salt_g: Optional[float] = Field(None, ge=0)
    max_extra_cost_eur: Optional[float] = Field(
        None, description='Largest cost increase allowed over the whole basket. A position '
                          'whose cost change is unknown, because the original or the '
                          'alternative has no price, keeps its original product.')


class OptimizeIn(BaseModel):
    items: list[BasketItemIn] = Field(min_length=1, max_length=50)
    objective: Literal['score', 'climate'] = 'score'
    limits: LimitsIn = LimitsIn()
    rejected: list[tuple[str, str]] = Field(
        default_factory=list, description='Swaps the shopper declined, as [from barcode, to barcode]')


@app.get('/health')
def health():
    catalog = load()
    report = json.loads((ROOT / 'data/general_catalog_report.json').read_text())
    return {'status': 'ok', 'catalog_version': report['version'], 'groups': len(catalog.rows),
            'objectives': list(OBJECTIVES)}


@app.get('/aisles')
def aisles():
    catalog = load()
    counts = {}
    for row in catalog.rows.values():
        counts[row['aisle']] = counts.get(row['aisle'], 0) + 1
    return [{'aisle': a, 'label': label, 'department': AISLE_DEPARTMENT[a], 'groups': counts.get(a, 0)}
            for a, label, _, _ in AISLES if counts.get(a)]


@app.get('/products')
def products(q: str = Query('', description='Name, brand or barcode prefix'),
             aisle: Optional[str] = None, limit: int = Query(20, ge=1, le=100)):
    if aisle and aisle not in AISLE_LABELS:
        raise HTTPException(422, f'Unknown aisle {aisle!r}')
    return [product_view(row) for row in load().search(q, aisle=aisle, limit=limit)]


@app.get('/products/{code}')
def product(code: str):
    catalog = load()
    return product_view(catalog.rows[group_for(code)])


@app.get('/products/{code}/alternatives')
def alternatives(code: str, objective: Literal['score', 'climate'] = 'score',
                 k: int = Query(5, ge=1, le=20)):
    catalog = load()
    gid = group_for(code)
    original = catalog.rows[gid]
    found = []
    for other in catalog.alternatives(gid, objective, k):
        row = catalog.rows[other]
        found.append({**product_view(row), 'similarity': round(catalog.encoder.cosine(gid, other), 4),
                      'co2_kg_per_kg_change': clean(row['co2_kg_per_kg'] - original['co2_kg_per_kg']),
                      'score_change': row['environmental_score'] - original['environmental_score']})
    return {'original': product_view(original), 'objective': objective, 'alternatives': found}


@app.post('/baskets/optimize')
def optimize_basket(body: OptimizeIn):
    catalog = load()
    items = [Item(group_for(it.code), it.quantity, it.locked) for it in body.items]
    if len({it.group_id for it in items}) != len(items):
        raise HTTPException(422, 'The same product (or a duplicate of it) appears twice in the basket.')
    rejected = set()
    for before, after in body.rejected:
        rejected.add((group_for(before), group_for(after)))
    limits = Limits(**body.limits.model_dump())
    result = optimize(catalog, items, limits, body.objective, rejected)
    if result.status == 'infeasible':
        return {'status': 'infeasible', 'message': result.message}
    return clean({'status': result.status, 'objective': result.objective, 'changes': result.changes,
                  'receipt': receipt(catalog, items, result.ids)})
