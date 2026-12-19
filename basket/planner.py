"""Plan a week of meals as a mixed-integer program (MILP), solved with HiGHS or SCIP.

The basket optimizers swap products one for one. A diet has more structure: a
week of breakfasts, lunches, dinners and snacks, nutritional targets that only
make sense over a day or a week, and a person who will not accept every change.
This module states that problem exactly (cf. Perignon et al. 2016; van Dooren
2018 for the diet-optimization literature it follows).

**Structure.** Every day has four meals made of *slots*. A slot holds at most one
food from the slot's role (``basket/foods.py``), with a portion in grams between
the role's bounds. Breakfast: a base (required), milk or yogurt, fruit, a drink,
a spread. Lunch and dinner are either *composed* (protein + starch + vegetables)
or one *complete dish* (optionally with vegetables), plus optional dessert, bread
and cooking fat. One optional snack.

**Variables.** ``z[slot, food]`` is binary (the food is chosen), ``q[slot, food]``
the grams, with ``lo * z <= q <= hi * z``. ``w[day, meal]`` is 1 for a complete
dish.

**Constraints.**
- Energy every day within the profile's tolerance; protein every day at least the
  target. Weekly averages meet every micronutrient minimum of
  ``basket/nutrition.py`` and stay under the saturated fat, salt and sugar limits.
- Variety: a protein or dish food at most twice a week and never twice a day;
  other lunch/dinner foods at most three times; snacks four; breakfast foods seven.
- Diet pattern (vegan to omnivore); flexitarian: meat in at most four lunches or
  dinners a week, red meat in at most two. Foods can be excluded by name.
- Optional: a weekly budget, a CO2 cap, EAT-Lancet upper bounds per food group,
  and a maximum number of *changes* from the user's usual week (a slot whose food
  differs from the usual one counts as one change).

**Objectives.** Minimize kg CO2e, cost, the EF single score (all 16 indicators),
the number of *changes* needed to meet every target, or the *deviation* from the usual week: the sum over CIQUAL sub-groups of the
absolute difference in weekly grams, relative to the usual amount (the
acceptability proxy of Perignon et al. 2016). A small secondary term prefers
foods that Open Prices sees often, as a proxy for being easy to buy.

All numbers come from ``data/foods.parquet``. The solver is exact up to the MIP
gap reported with the plan (default 0.5 %). HiGHS solves problems without a change
budget; SCIP solves those with one, because on them it finds good weeks within the
time limit where HiGHS often finds none (measured on the three personas, see
``docs/MEAL_PLANNER.md``). A plan stopped by the time limit reports its proven gap.
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
from dataclasses import dataclass, field

from ortools.linear_solver import pywraplp

from basket.foods import (
    EAT_LANCET, FLEXITARIAN_MEAT_MEALS, FLEXITARIAN_RED_MEALS, IMPACTS, NUTRIENTS, Foods, allowed, base_name,
)
from basket.nutrition import Profile, Targets, adequacy, targets

DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
MEALS = ('breakfast', 'lunch', 'dinner', 'snack')
# meal -> slots (slot name, role, required). Lunch and dinner: see COMPOSED.
SLOTS = {
    'breakfast': (('base', 'bf_base', True), ('dairy', 'bf_dairy', False), ('fruit', 'fruit', False),
                  ('drink', 'drink', False), ('spread', 'spread', False)),
    'lunch': (('protein', 'protein', None), ('starch', 'starch', None), ('vegetable', 'vegetable', None),
              ('dish', 'dish', None), ('dessert', 'dessert', False), ('bread', 'bread_side', False),
              ('fat', 'fat', False)),
    'snack': (('snack', 'snack', False),),
}
SLOTS['dinner'] = SLOTS['lunch']
COMPOSED = ('lunch', 'dinner')
MAX_REPEATS = {'protein': 2, 'dish': 2, 'starch': 3, 'vegetable': 3, 'dessert': 3, 'bread': 7, 'fat': 14,
               'snack': 4, 'base': 7, 'dairy': 7, 'fruit': 7, 'drink': 7, 'spread': 7}
CANDIDATES_PER_SUBGROUP = 6        # per role and CIQUAL sub-sub-group, the most-priced foods
ROLE_CANDIDATES = {'vegetable': 24, 'fruit': 14, 'starch': 10}   # roles with few sub-sub-groups
OBJECTIVES = ('co2', 'cost', 'ef', 'deviation', 'changes', 'feasible')
TIME_LIMIT_SECONDS = 30.0
MIP_GAP = 0.005


@dataclass
class Request:
    profile: Profile = field(default_factory=Profile)
    pattern: str = 'omnivore'
    objective: str = 'co2'
    country: str | None = None              # 'FR' or 'ES' prices where known
    baseline: dict | None = None            # (day, meal, slot) -> (food code, grams)
    max_changes: int | None = None
    max_cost_eur: float | None = None       # per week
    max_co2_kg: float | None = None         # per week
    eat_lancet_bounds: bool = False
    excluded: tuple = ()                    # CIQUAL codes
    days: int = 7
    candidates_per_subgroup: int = CANDIDATES_PER_SUBGROUP
    time_limit: float = TIME_LIMIT_SECONDS
    change_penalty: float = 0.0             # added to the objective per change (objective units)
    solver: str | None = None               # 'HIGHS' or 'SCIP'; None chooses (SCIP under a change budget)
    seed: int = 0                           # SCIP random seed shift, for a second attempt


@dataclass
class Plan:
    status: str
    items: list = field(default_factory=list)   # dicts: day, meal, slot, code, name, grams
    totals: dict = field(default_factory=dict)
    daily: list = field(default_factory=list)
    nutrition: dict = field(default_factory=dict)
    changes: int | None = None
    deviation: float | None = None
    objective: str = 'co2'
    solve_seconds: float = 0.0
    gap: float | None = None
    message: str = ''
    variables: int = 0
    solver: str = ''


# --------------------------------------------------------------------------- evaluation

def item_values(food: dict, grams: float, price: float) -> dict:
    kg = grams / 1000
    values = {k: food[k] * kg for k in IMPACTS}
    values.update({n: food[n] * grams / 100 for n in NUTRIENTS})
    values['cost_eur'] = price * kg
    return values


def evaluate(foods: Foods, items: list[dict], request: Request, t: Targets | None = None) -> dict:
    """Totals, daily values and nutrition scores of any list of plan items."""
    t = t or targets(request.profile)
    days = request.days
    per_day = [defaultdict(float) for _ in range(days)]
    groups = defaultdict(float)
    for it in items:
        food = foods.rows[it['code']]
        values = item_values(food, it['grams'], foods.price(food, request.country))
        for k, v in values.items():
            per_day[DAYS.index(it['day'])][k] += v
        if food['eat_group'] and food['eat_group'] in EAT_LANCET:
            groups[food['eat_group']] += it['grams'] * food['eat_factor'] / days
    week = defaultdict(float)
    for d in per_day:
        for k, v in d.items():
            week[k] += v
    average = {k: v / days for k, v in week.items()}
    return {
        'week': dict(week),
        'daily_average': average,
        'daily': [dict(d) for d in per_day],
        'eat_lancet_g_per_day': dict(groups),
        'nutrition': adequacy(average, t, request.profile.b12_supplement),
    }


def changes_between(baseline: dict, items: list[dict]) -> int:
    chosen = {(it['day'], it['meal'], it['slot']): it['code'] for it in items}
    keys = set(baseline) | set(chosen)
    return sum(chosen.get(k) != (baseline.get(k) or (None,))[0] for k in keys)


def group_grams(foods: Foods, items) -> dict:
    out = defaultdict(float)
    for it in items:
        out[foods.rows[it['code']]['subgroup_en']] += it['grams']
    return out


def deviation_between(foods: Foods, baseline_items: list[dict], items: list[dict]) -> float:
    """Sum over CIQUAL sub-groups of |weekly grams - usual grams| / usual grams (floor 100 g)."""
    before, after = group_grams(foods, baseline_items), group_grams(foods, items)
    return sum(abs(after.get(g, 0) - before.get(g, 0)) / max(before.get(g, 0), 100.0)
               for g in set(before) | set(after))


def baseline_items(baseline: dict) -> list[dict]:
    return [{'day': d, 'meal': m, 'slot': s, 'code': code, 'grams': grams}
            for (d, m, s), (code, grams) in sorted(baseline.items())]


# --------------------------------------------------------------------------- candidates

def candidates(foods: Foods, role: str, request: Request, keep=()) -> list[dict]:
    """Foods of a role allowed by the pattern: the most-priced few per CIQUAL sub-sub-group.

    Open Prices observation counts serve as a proxy for how commonly a food is
    bought; near-duplicates (same name before the first comma) keep one entry.
    Foods of the usual week are always kept so that "no change" stays feasible.
    """
    pool = foods.with_role(role, request.pattern, request.excluded)
    by_group = defaultdict(list)
    for f in pool:
        by_group[f['subsubgroup_en']].append(f)
    chosen = {}
    for group, members in by_group.items():
        seen = set()
        ranked = sorted(members, key=lambda f: (-(f['price_observations'] or 0), f['price_source'] != 'observed',
                                                len(f['name_en']), f['code']))
        for f in ranked:
            key = base_name(f['name_en'])
            if key in seen:
                continue
            seen.add(key)
            chosen[f['code']] = f
            if len(seen) >= ROLE_CANDIDATES.get(role, request.candidates_per_subgroup):
                break
    for code in keep:
        f = foods.rows.get(code)
        if f is not None and role in f['roles'] and allowed(f['tags'], request.pattern):
            chosen[code] = f
    return sorted(chosen.values(), key=lambda f: f['code'])


# --------------------------------------------------------------------------- model

PENALTY_STEPS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
RETRY_FACTOR = 3
PRIMARY = {'co2': 'co2_kg', 'cost': 'cost_eur', 'ef': 'ef_mpt'}


def _better(a: Plan, b: Plan, objective: str) -> Plan:
    """The plan with the lower primary objective (each must have a week)."""
    if objective in PRIMARY:
        return a if a.totals[PRIMARY[objective]] <= b.totals[PRIMARY[objective]] else b
    if objective == 'deviation':
        return a if a.deviation <= b.deviation else b
    return a if (a.gap or 0) <= (b.gap or 0) else b


def solve(foods: Foods, request: Request) -> Plan:
    """Solve the week exactly; if a change budget leaves the solver without any week in time, fall back.

    Capped problems go to SCIP, which usually returns a week with a proven gap. If it finds
    none in time, the fallback (a Lagrangian-style penalty) drops the hard cap on changes
    and charges every change in the objective instead, which solves far more easily; the
    penalty grows until the plan fits the budget. The returned plan then meets every
    constraint but is not proven optimal; its status is ``feasible`` and its message
    says so.
    """
    from dataclasses import replace
    plan = _solve(foods, request)
    if plan.status == 'timeout' and (request.max_changes is None or not request.baseline) \
            and request.objective != 'feasible':
        # No change budget to relax: one longer attempt with the other solver before giving up.
        other = 'SCIP' if plan.solver == 'HIGHS' else 'HIGHS'
        retry = _solve(foods, replace(request, solver=other, time_limit=request.time_limit * RETRY_FACTOR))
        retry.solve_seconds += plan.solve_seconds
        return retry
    if plan.solver == 'SCIP' and plan.status == 'feasible' and plan.gap is not None \
            and plan.gap > 2 * MIP_GAP and plan.solve_seconds < 0.8 * request.time_limit:
        # SCIP occasionally stops early with a poor week (seen in about one capped run in ten,
        # not reproducible in isolation): try once more with another random seed, keep the better.
        again = _solve(foods, replace(request, seed=request.seed + 1,
                                      time_limit=max(5.0, request.time_limit - plan.solve_seconds)))
        spent = plan.solve_seconds + again.solve_seconds
        if again.status in ('optimal', 'feasible'):
            plan = _better(again, plan, request.objective)
        plan.solve_seconds = spent
        return plan
    if plan.status != 'timeout' or request.max_changes is None or not request.baseline \
            or request.objective in ('changes', 'feasible'):
        return plan
    usual = evaluate(foods, baseline_items(request.baseline), request)['week']
    unit = {'co2': usual['co2_kg'], 'cost': usual['cost_eur'], 'ef': usual['ef_mpt'],
            'deviation': 1.0}[request.objective] / max(1, len(request.baseline))
    spent = plan.solve_seconds
    for step in PENALTY_STEPS:
        relaxed = _solve(foods, replace(request, max_changes=None, change_penalty=step * unit,
                                        time_limit=min(15.0, request.time_limit)))
        spent += relaxed.solve_seconds
        if relaxed.status in ('optimal', 'feasible') and relaxed.changes <= request.max_changes:
            relaxed.status = 'feasible'
            relaxed.solve_seconds = spent
            relaxed.message = (f'Found by the penalty fallback (each change charged {step:g}× the average item); '
                               'meets every constraint, not proven optimal.')
            return relaxed
    plan.solve_seconds = spent
    return plan


def _solve(foods: Foods, request: Request) -> Plan:
    if request.objective not in OBJECTIVES:
        raise ValueError(f'objective must be one of {OBJECTIVES}')
    if request.objective in ('deviation', 'changes') and not request.baseline:
        raise ValueError(f'the {request.objective} objective needs a usual week (baseline)')
    t = targets(request.profile)
    started = time.perf_counter()
    backend = request.solver or ('SCIP' if request.baseline and request.max_changes is not None
                                 and request.objective != 'feasible' else 'HIGHS')
    solver = pywraplp.Solver.CreateSolver(backend) or pywraplp.Solver.CreateSolver('SCIP')
    inf = solver.infinity()
    days = DAYS[:request.days]
    baseline = request.baseline or {}
    keep_by_role = defaultdict(set)
    for (d, m, s), (code, _) in baseline.items():
        role = dict((name, role) for name, role, _ in SLOTS[m])[s]
        keep_by_role[role].add(code)
    pools = {role: candidates(foods, role, request, keep_by_role[role])
             for role in {r for slots in SLOTS.values() for _, r, _ in slots}}

    z, q, slot_of = {}, {}, {}
    for d in days:
        for m in MEALS:
            for s, role, _ in SLOTS[m]:
                for f in pools[role]:
                    key = (d, m, s, f['code'])
                    z[key] = solver.BoolVar('')
                    q[key] = solver.NumVar(0, inf, '')
                    lo, hi = f['roles'][role][1:]
                    solver.Add(q[key] >= lo * z[key])
                    solver.Add(q[key] <= hi * z[key])
                    slot_of[key] = role
    w = {(d, m): solver.BoolVar('') for d in days for m in COMPOSED}

    index = defaultdict(list)           # (d, m, s) -> keys
    for k in z:
        index[k[:3]].append(k)
    for d in days:
        for m in MEALS:
            for s, role, required in SLOTS[m]:
                total = sum(z[k] for k in index[(d, m, s)])
                if m in COMPOSED and s in ('protein', 'starch'):
                    solver.Add(total == 1 - w[(d, m)])
                elif m in COMPOSED and s == 'dish':
                    solver.Add(total == w[(d, m)])
                elif m in COMPOSED and s == 'vegetable':
                    solver.Add(total >= 1 - w[(d, m)])
                    solver.Add(total <= 1)
                elif required:
                    solver.Add(total == 1)
                else:
                    solver.Add(total <= 1)
        solver.Add(sum(z[k] for s in ('dairy', 'fruit') for k in index[(d, 'breakfast', s)]) >= 1)

    # ---------------------------------------------------------------- nutrition
    def nutrient(keys, n):
        return sum(foods.rows[k[3]][n] / 100 * q[k] for k in keys)

    by_day = defaultdict(list)
    for k in z:
        by_day[k[0]].append(k)
    for d in days:
        energy = nutrient(by_day[d], 'energy_kcal')
        solver.Add(energy >= t.energy_low)
        solver.Add(energy <= t.energy_high)
        solver.Add(nutrient(by_day[d], 'protein_g') >= t.protein_min_g)
    n_days = len(days)
    all_keys = list(z)
    for n, minimum in t.minima.items():
        solver.Add(nutrient(all_keys, n) >= minimum * n_days)
    solver.Add(nutrient(all_keys, 'sat_fat_g') <= t.sat_fat_max_g * n_days)
    solver.Add(nutrient(all_keys, 'salt_g') <= t.salt_max_g * n_days)
    solver.Add(nutrient(all_keys, 'sugars_g') <= t.sugars_max_g * n_days)

    # ---------------------------------------------------------------- variety and pattern
    by_food_slot = defaultdict(list)
    for k in z:
        by_food_slot[(k[2], k[3])].append(z[k])
    for (s, _), flags in by_food_slot.items():
        if len(flags) > MAX_REPEATS[s]:
            solver.Add(sum(flags) <= MAX_REPEATS[s])
    for d in days:
        mains = defaultdict(list)
        for k in by_day[d]:
            if k[2] in ('protein', 'dish'):
                mains[k[3]].append(z[k])
        for flags in mains.values():
            if len(flags) > 1:
                solver.Add(sum(flags) <= 1)
    if request.pattern == 'flexitarian':
        meat = [z[k] for k in z if k[2] in ('protein', 'dish') and foods.rows[k[3]]['is_meat']]
        red = [z[k] for k in z if k[2] in ('protein', 'dish') and foods.rows[k[3]]['is_red_meat']]
        solver.Add(sum(meat) <= FLEXITARIAN_MEAT_MEALS * n_days / 7)
        solver.Add(sum(red) <= FLEXITARIAN_RED_MEALS * n_days / 7)
    if request.eat_lancet_bounds:
        scale = t.energy_kcal / 2500
        for group, (_, _, upper) in EAT_LANCET.items():
            keys = [k for k in z if foods.rows[k[3]]['eat_group'] == group]
            if keys:
                solver.Add(sum(foods.rows[k[3]]['eat_factor'] * q[k] for k in keys) <= upper * scale * n_days)

    # ---------------------------------------------------------------- impacts and cost
    def impact(column):
        return sum(foods.rows[k[3]][column] / 1000 * q[k] for k in z)

    price = {code: foods.price(foods.rows[code], request.country) for code in {k[3] for k in z}}
    co2 = impact('co2_kg')
    cost = sum(price[k[3]] / 1000 * q[k] for k in z)
    ef = impact('ef_mpt')
    if request.max_cost_eur is not None:
        solver.Add(cost <= request.max_cost_eur * n_days / 7)
    if request.max_co2_kg is not None:
        solver.Add(co2 <= request.max_co2_kg * n_days / 7)

    # ---------------------------------------------------------------- the usual week
    deviation = n_changes = 0
    base_items = baseline_items(baseline)
    if baseline:
        kept = [z[(d, m, s, code)] for (d, m, s), (code, _) in baseline.items() if (d, m, s, code) in z]
        # a slot is unchanged when it keeps its usual food; empty usual slots must stay empty
        empty_slots = [k for k in z if k[:3] not in baseline]
        n_changes = len(baseline) - sum(kept) + sum(z[k] for k in empty_slots)
        if request.max_changes is not None:
            solver.Add(n_changes <= request.max_changes)
        usual = group_grams(foods, base_items)
        groups = set(usual) | {foods.rows[k[3]]['subgroup_en'] for k in z}
        terms = []
        for g in groups:
            amount = sum(q[k] for k in z if foods.rows[k[3]]['subgroup_en'] == g)
            plus, minus = solver.NumVar(0, inf, ''), solver.NumVar(0, inf, '')
            solver.Add(amount - usual.get(g, 0) == plus - minus)
            terms.append((plus + minus) * (1 / max(usual.get(g, 0), 100.0)))
        deviation = sum(terms)

    # ---------------------------------------------------------------- objective
    familiarity = sum(z[k] / math.log(3 + (foods.rows[k[3]]['price_observations'] or 0)) for k in z)
    primary = {'co2': co2, 'cost': cost, 'ef': ef, 'deviation': deviation,
               'changes': n_changes, 'feasible': 0}[request.objective]
    secondary = 0.01 * deviation if baseline and request.objective not in ('deviation', 'changes') else 0
    if request.objective == 'changes':
        secondary = 0.001 * co2          # among the fewest-change weeks, the lowest-CO2 one
    if request.objective == 'feasible':
        solver.Minimize(0)              # any week that meets every constraint
    else:
        penalty = request.change_penalty * n_changes if baseline and request.change_penalty else 0
        solver.Minimize(primary + secondary + penalty + 0.001 * familiarity)
    solver.SetTimeLimit(int(request.time_limit * 1000))
    try:
        solver.SetSolverSpecificParametersAsString(
            f'limits/gap = {MIP_GAP}\nrandomization/randomseedshift = {request.seed}\n' if backend == 'SCIP'
            else f'mip_rel_gap={MIP_GAP}\n')
    except Exception:   # noqa: BLE001 - not every backend takes the string
        pass
    status = solver.Solve()
    seconds = time.perf_counter() - started
    plan = Plan(status='infeasible', objective=request.objective, solve_seconds=seconds, variables=len(z) * 2,
                solver=backend)
    if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        if status == pywraplp.Solver.INFEASIBLE:
            plan.message = ('No week meets every target with these settings. Allow more changes, raise the budget, '
                            'relax the pattern or add the B12 supplement for a vegan plan.')
        else:
            plan.status = 'timeout'
            plan.message = (f'The solver found no week within {request.time_limit:.0f} s. Allow more changes or '
                            'try again with fewer constraints.')
        return plan
    items = []
    for k, flag in z.items():
        if flag.solution_value() > 0.5 and q[k].solution_value() > 0.5:
            d, m, s, code = k
            items.append({'day': d, 'meal': m, 'slot': s, 'code': code, 'name': foods.rows[code]['name_en'],
                          'grams': round(q[k].solution_value(), 1)})
    order = {(m, s): i for i, (m, s) in enumerate((m, s) for m in MEALS for s, _, _ in SLOTS[m])}
    items.sort(key=lambda it: (DAYS.index(it['day']), order[(it['meal'], it['slot'])]))
    result = evaluate(foods, items, request, t)
    plan.status = 'optimal' if status == pywraplp.Solver.OPTIMAL else 'feasible'
    plan.items = items
    plan.totals = result['week']
    plan.daily = result['daily']
    plan.nutrition = {**result['nutrition'], 'eat_lancet_g_per_day': result['eat_lancet_g_per_day'],
                      'daily_average': result['daily_average']}
    if baseline:
        plan.changes = changes_between(baseline, items)
        plan.deviation = deviation_between(foods, base_items, items)
    try:
        best = solver.Objective().BestBound()
        value = solver.Objective().Value()
        plan.gap = abs(value - best) / max(abs(value), 1e-9)
    except Exception:   # noqa: BLE001
        plan.gap = None
    if plan.status == 'feasible' and plan.gap is not None:
        plan.message = (f'Stopped at the {request.time_limit:.0f} s limit; proven within {plan.gap:.1%} '
                        'of the best possible week.')
    return plan


# --------------------------------------------------------------------------- frontier

def frontier(foods: Foods, request: Request, points: int = 6) -> list[dict]:
    """Cost against kg CO2e: the cheapest week for a ladder of CO2 caps (epsilon-constraint).

    The two ends are the cheapest week (no CO2 cap) and the lowest-CO2 week. Every
    point is an exactly solved plan, so the curve is the Pareto frontier of the
    two objectives under every other constraint of ``request``, up to the MIP gap.
    """
    from dataclasses import replace
    request = replace(request, time_limit=min(request.time_limit, 12.0))
    cheapest = solve(foods, replace(request, objective='cost', max_co2_kg=None))
    greenest = solve(foods, replace(request, objective='co2', max_cost_eur=None))
    if {cheapest.status, greenest.status} - {'optimal', 'feasible'}:
        return []
    high, low = cheapest.totals['co2_kg'], greenest.totals['co2_kg']
    plans = [cheapest]
    for i in range(1, points - 1):
        cap = high - (high - low) * i / (points - 1)
        plans.append(solve(foods, replace(request, objective='cost', max_co2_kg=cap)))
    plans.append(greenest)
    out = []
    for p in plans:
        if p.status not in ('optimal', 'feasible'):
            continue
        out.append({'co2_kg': p.totals['co2_kg'], 'cost_eur': p.totals['cost_eur'], 'ef_mpt': p.totals['ef_mpt'],
                    'mar': p.nutrition['mar'], 'changes': p.changes, 'deviation': p.deviation, 'plan': p})
    return out


def adequacy_floor(foods: Foods, request: Request, high: int | None = None) -> tuple[int, bool] | None:
    """Fewest changes to the usual week that let it meet every constraint (binary search).

    Each probe is a pure feasibility problem with a cap on changes; HiGHS proves the
    infeasible ones quickly. Returns ``(k, exact)``: when a probe below ``k`` hit the
    time limit instead of proving infeasibility, ``exact`` is False and ``k`` is an
    upper bound on the true floor. None when no number of changes works.
    """
    from dataclasses import replace
    if not request.baseline:
        return None
    timed_out = False

    def probe(k):
        nonlocal timed_out
        status = solve(foods, replace(request, objective='feasible', max_changes=k)).status
        if status == 'timeout':
            timed_out = True
        return status in ('optimal', 'feasible')

    high = min(len(request.baseline), 24) if high is None else high
    while not probe(high):
        if high >= len(request.baseline):
            return None
        high = min(len(request.baseline), high * 2)
    low = -1                     # probe(low) is false (or timed out), probe(high) is true
    while high - low > 1:
        mid = (low + high) // 2
        if probe(mid):
            high = mid
        else:
            low = mid
    return high, not timed_out


def ladder(foods: Foods, request: Request, steps=(0, 2, 4, 6, 8, 10, 15, 20, 30)) -> list[dict]:
    """The best week for each number of changes allowed: how fast the saving grows with effort.

    Starts from the fewest changes that make the usual week meet every target (the
    *adequacy floor*); below it no plan exists.
    """
    from dataclasses import replace
    if not request.baseline:
        return []
    request = replace(request, time_limit=min(request.time_limit, 20.0))
    found = adequacy_floor(foods, request)
    if found is None:
        return []
    k, exact = found
    floor = solve(foods, replace(request, max_changes=k))
    if floor.status not in ('optimal', 'feasible'):
        return []
    out = [{'max_changes': k, 'floor': True, 'exact': exact, 'plan': floor, 'timed_out': False}]
    for k in steps:
        if k <= out[0]['max_changes']:
            continue
        plan = solve(foods, replace(request, max_changes=k))
        previous = out[-1]['plan']
        if plan.status in ('optimal', 'feasible') and plan.totals['co2_kg'] <= previous.totals['co2_kg'] + 1e-9:
            out.append({'max_changes': k, 'floor': False, 'plan': plan, 'timed_out': plan.status == 'feasible'})
        else:
            # A week allowed fewer changes is still allowed here: keep it rather than report nothing.
            out.append({'max_changes': k, 'floor': False, 'plan': previous, 'timed_out': True, 'kept': True})
    return out
