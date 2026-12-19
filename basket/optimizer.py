"""Optimize a basket of any size and aisle with a constraint solver (pipeline step 10).

The breakfast page enumerates at most 4^3 combinations. A shop basket can hold
many products, so the general optimizer states the same decision as a small
integer program and solves it exactly with OR-Tools CP-SAT, the solver named in
the team's Session 2 stack:

- one binary choice per basket position and option (keep the original, or one of
  the retrieved alternatives of ``GeneralCatalog.alternatives``);
- locked positions keep the original; at most ``max_changes`` positions change;
- optional whole-basket limits: sugars and salt maxima, a protein minimum, and a
  cost limit. The cost limit binds over the whole basket: a position whose cost
  change cannot be computed, because the original or the alternative has no
  price, is held at its original product, so the bound covers every change made;
- objective ``score``: maximize the sum of published France-context scores, every
  product weighted equally, as on the breakfast page; objective ``climate``:
  minimize the basket's kg CO2e (Agribalyse kg CO2e per kg times quantity).
  Ties go to fewer changes, then to the more similar alternatives.

Quantities are integers inside the solver (milligrams of nutrients, grams of CO2e,
cents), so the result is exact for those units.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from basket.general import NEIGHBOURS, NUTRIENTS, GeneralCatalog, kg

OBJECTIVES = ('score', 'climate')
TIME_LIMIT_SECONDS = 10.0


@dataclass
class Item:
    group_id: int
    quantity: float            # g or ml, in the product's comparison unit
    locked: bool = False


@dataclass
class Limits:
    max_changes: int = 3
    max_sugars_g: float | None = None
    min_proteins_g: float | None = None
    max_salt_g: float | None = None
    max_extra_cost_eur: float | None = None   # cost increase allowed over the whole basket


@dataclass
class Result:
    status: str                                 # optimal, feasible or infeasible
    ids: tuple = ()
    changes: int = 0
    objective: str = 'score'
    options: list = field(default_factory=list)  # considered option ids per position
    message: str = ''


def nutrients(row, quantity) -> dict:
    return {n: row[f'{n}_g_per_100'] * quantity / 100 for n in NUTRIENTS}


def co2_kg(row, quantity) -> float:
    return row['co2_kg_per_kg'] * kg(quantity)


def cost_eur(row, quantity) -> float | None:
    return None if row['eur_per_kg'] is None else row['eur_per_kg'] * kg(quantity)


def basket_totals(catalog: GeneralCatalog, ids, items) -> dict:
    rows = [catalog.rows[i] for i in ids]
    totals = {n: sum(nutrients(r, it.quantity)[n] for r, it in zip(rows, items)) for n in NUTRIENTS}
    totals['co2_kg'] = sum(co2_kg(r, it.quantity) for r, it in zip(rows, items))
    totals['score_sum'] = sum(r['environmental_score'] for r in rows)
    costs = [cost_eur(r, it.quantity) for r, it in zip(rows, items)]
    totals['cost_eur_known'] = sum(c for c in costs if c is not None)
    totals['priced_positions'] = sum(c is not None for c in costs)
    return totals


def candidate_options(catalog, items, objective, rejected=(), k=NEIGHBOURS):
    options = []
    for item in items:
        swaps = [] if item.locked else [other for other in catalog.alternatives(item.group_id, objective, k)
                                        if (item.group_id, other) not in rejected]
        options.append([item.group_id, *swaps])
    return options


def optimize(catalog: GeneralCatalog, items: list[Item], limits: Limits | None = None,
             objective: str = 'score', rejected=()) -> Result:
    if objective not in OBJECTIVES:
        raise ValueError(f'objective must be one of {OBJECTIVES}')
    limits = limits or Limits()
    options = candidate_options(catalog, items, objective, rejected)
    model = cp_model.CpModel()
    choose = [[model.NewBoolVar(f'x{p}_{o}') for o in range(len(opts))] for p, opts in enumerate(options)]
    for flags in choose:
        model.AddExactlyOne(flags)
    changed = [sum(flags[1:]) for flags in choose]
    model.Add(sum(changed) <= max(0, limits.max_changes))

    def linear(value_of):
        return sum(int(round(value_of(catalog.rows[gid], item))) * flag
                   for item, opts, flags in zip(items, options, choose)
                   for gid, flag in zip(opts, flags))

    mg = {n: linear(lambda r, it, n=n: nutrients(r, it.quantity)[n] * 1000) for n in NUTRIENTS}
    if limits.max_sugars_g is not None:
        model.Add(mg['sugars'] <= int(round(limits.max_sugars_g * 1000)))
    if limits.max_salt_g is not None:
        model.Add(mg['salt'] <= int(round(limits.max_salt_g * 1000)))
    if limits.min_proteins_g is not None:
        model.Add(mg['proteins'] >= int(round(limits.min_proteins_g * 1000)))
    if limits.max_extra_cost_eur is not None:
        delta = []
        for item, opts, flags in zip(items, options, choose):
            before = cost_eur(catalog.rows[item.group_id], item.quantity)
            for gid, flag in zip(opts[1:], flags[1:]):
                after = cost_eur(catalog.rows[gid], item.quantity)
                if before is None or after is None:
                    model.Add(flag == 0)      # cost change unknown: the limit could not hold it
                else:
                    delta.append(int(round((after - before) * 100)) * flag)
        model.Add(sum(delta) <= int(round(limits.max_extra_cost_eur * 100)))

    similarity = sum(int(round(catalog.encoder.cosine(item.group_id, gid) * 1000)) * flag
                     for item, opts, flags in zip(items, options, choose)
                     for gid, flag in zip(opts[1:], flags[1:]))
    n_changes = sum(changed)
    if objective == 'climate':
        grams = linear(lambda r, it: co2_kg(r, it.quantity) * 1000)
        primary = grams
    else:
        primary = -linear(lambda r, it: r['environmental_score'])
    # Lexicographic: primary first, then fewer changes, then higher similarity.
    weight_changes = 1000 * (len(items) + 1) + 1
    weight_primary = weight_changes * (len(items) + 1) + 1
    model.Minimize(primary * weight_primary + n_changes * weight_changes - similarity)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = TIME_LIMIT_SECONDS
    solver.parameters.num_workers = 1                 # deterministic
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Result('infeasible', objective=objective, options=options,
                      message='No basket among the retrieved alternatives meets every limit.')
    ids = tuple(opts[next(o for o, flag in enumerate(flags) if solver.Value(flag))]
                for opts, flags in zip(options, choose))
    return Result('optimal' if status == cp_model.OPTIMAL else 'feasible', ids,
                  sum(a != b for a, b in zip(ids, (it.group_id for it in items))), objective, options)
