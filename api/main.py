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
from flat.service import router as flat_router

app = FastAPI(
    title='Basket Optimizer API',
    version='1.0.0',
    description=('Greener grocery swaps from Open Food Facts, Agribalyse and Open Prices. '
                 'PAIBS Group 6, Hackathon 1.'),
)

app.include_router(flat_router)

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


# --------------------------------------------------------------------------- week planner

from basket.foods import DIET_PATTERNS, foods as load_foods  # noqa: E402
from basket.nutrition import Profile  # noqa: E402
from basket.personas import PERSONAS, week as persona_week  # noqa: E402
from basket.planner import OBJECTIVES as PLAN_OBJECTIVES, Request as PlanRequest, baseline_items, solve  # noqa: E402
from basket import abatement, uncertainty  # noqa: E402

FOOD_FIELDS = ('code', 'ciqual_code', 'name_en', 'group_en', 'subgroup_en', 'co2_kg', 'ef_mpt', 'water_m3', 'land_pt',
               'eur_per_kg', 'price_source', 'energy_kcal', 'protein_g', 'fibre_g', 'iron_mg', 'calcium_mg',
               'vitamin_b12_ug', 'dqr', 'eat_group')


class UsualItem(BaseModel):
    day: Literal['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    meal: Literal['breakfast', 'lunch', 'dinner', 'snack']
    slot: str
    code: str = Field(description='Food code (Agribalyse code, equal to the CIQUAL code except for variants), see GET /foods')
    grams: float = Field(gt=0, le=1000)


class PlanBody(BaseModel):
    persona: Optional[str] = Field(None, description=f'One of {sorted(PERSONAS)}; ignored when usual_week is given')
    usual_week: Optional[list[UsualItem]] = None
    pattern: Literal[tuple(DIET_PATTERNS)] = 'omnivore'
    objective: Literal[tuple(o for o in PLAN_OBJECTIVES if o != 'feasible')] = 'co2'
    sex: Literal['female', 'male'] = 'female'
    energy_kcal: Optional[float] = Field(None, ge=1200, le=4000)
    max_changes: Optional[int] = Field(10, ge=0)
    max_cost_eur: Optional[float] = Field(None, gt=0)
    country: Optional[Literal['FR', 'ES']] = None
    eat_lancet_bounds: bool = False
    b12_supplement: bool = False


@app.get('/foods', tags=['week planner'])
def list_foods(q: str = '', role: Optional[str] = None, limit: int = Query(30, ge=1, le=200)):
    """Generic foods (Agribalyse x CIQUAL x Open Prices) by name and meal role."""
    return [clean({**{k: r[k] for k in FOOD_FIELDS}, 'roles': sorted(r['roles'])})
            for r in load_foods().search(q, role, limit)]


@app.get('/personas', tags=['week planner'])
def personas():
    return [{'id': k, 'label': v[0], 'description': v[1]} for k, v in PERSONAS.items()]


@app.post('/plans/optimize', tags=['week planner'])
def optimize_week(body: PlanBody):
    """Plan a week that meets every nutrient target; returns the plan, the abatement options and the uncertainty."""
    foods = load_foods()
    if body.usual_week:
        usual = {(i.day, i.meal, i.slot): (i.code, i.grams) for i in body.usual_week}
        unknown = sorted({i.code for i in body.usual_week if i.code not in foods.rows})
        if unknown:
            raise HTTPException(422, f'unknown food codes: {unknown}')
    else:
        persona = body.persona or 'omnivore'
        if persona not in PERSONAS:
            raise HTTPException(422, f'persona must be one of {sorted(PERSONAS)}')
        usual = persona_week(persona)
    request = PlanRequest(profile=Profile(sex=body.sex, energy_kcal=body.energy_kcal,
                                          b12_supplement=body.b12_supplement),
                          pattern=body.pattern, objective=body.objective, country=body.country, baseline=usual,
                          max_changes=body.max_changes, max_cost_eur=body.max_cost_eur,
                          eat_lancet_bounds=body.eat_lancet_bounds)
    try:
        plan = solve(foods, request)
    except (ValueError, KeyError) as error:
        raise HTTPException(422, str(error)) from error
    if plan.status not in ('optimal', 'feasible'):
        return {'status': plan.status, 'message': plan.message}
    before = baseline_items(usual)
    options = abatement.measures(foods, before, plan.items, body.country)
    mc = uncertainty.compare(foods, before, plan.items)
    mc.pop('saving_samples', None)
    return clean({
        'status': plan.status, 'solve_seconds': plan.solve_seconds, 'changes': plan.changes,
        'items': plan.items, 'totals_week': plan.totals,
        'nutrition': {k: plan.nutrition[k] for k in ('mar', 'mer', 'below', 'above', 'ratios', 'limits')},
        'abatement_options': [{k: o[k] for k in ('label', 'kind', 'occurrences', 'co2_saved_kg', 'extra_cost_eur',
                                                 'eur_per_kg_saved')} for o in options],
        'uncertainty': mc,
    })
