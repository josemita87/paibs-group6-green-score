"""Measure the week planner on the three illustrative usual weeks.

For every persona: the usual week's footprint, cost and nutrient adequacy; the
adequacy floor (fewest changes to meet every target); the best week for a ladder
of change budgets under three objectives (kg CO2e, EF single score, cost); the
Monte Carlo interval of each saving; and how other indicators move (burden
shifting). Writes ``output/planner/planner_results.json`` and a Markdown table
``output/planner/planner_results.md``. Solver results can vary slightly with the
machine when a solve stops at its time limit; each entry records its status.

Run: ``python scripts/evaluate_planner.py`` (about 10-20 minutes).
"""
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket import abatement, uncertainty  # noqa: E402
from basket.foods import Foods  # noqa: E402
from basket.personas import PERSONAS, week  # noqa: E402
from basket.planner import Request, adequacy_floor, baseline_items, evaluate, solve  # noqa: E402

OUT = ROOT / 'output/planner'
STEPS = (10, 20, None)
INDICATORS = ('co2_kg', 'ef_mpt', 'water_m3', 'land_pt', 'eutroph_marine_kgn', 'acidification_mol', 'cost_eur')


def describe(foods, items, request, usual_items=None):
    ev = evaluate(foods, items, request)
    out = {k: round(ev['week'][k], 4) for k in INDICATORS}
    out['mar'] = round(ev['nutrition']['mar'], 2)
    out['below'] = ev['nutrition']['below']
    out['above'] = ev['nutrition']['above']
    if usual_items is not None:
        mc = uncertainty.compare(foods, usual_items, items, draws=4000, seed=0)
        out['saving_p05'] = round(mc['saving']['p05'], 3)
        out['saving_p95'] = round(mc['saving']['p95'], 3)
        out['probability_saving'] = round(mc['probability_saving'], 4)
        options = abatement.measures(foods, usual_items, items, request.country)
        out['money_saving_options'] = sum(1 for o in options if o['co2_saved_kg'] > 0 and o['extra_cost_eur'] < 0)
        out['options'] = len(options)
    return out


def main():
    foods = Foods()
    results = {'personas': {}, 'note': 'Illustrative usual weeks; female reference adult, 2000 kcal; all prices.'}
    started = time.time()
    for persona in PERSONAS:
        usual = week(persona)
        usual_items = baseline_items(usual)
        base = Request(baseline=usual, time_limit=30.0)
        entry = {'label': PERSONAS[persona][0], 'usual': describe(foods, usual_items, base), 'plans': []}
        found = adequacy_floor(foods, replace(base, time_limit=20.0))
        entry['adequacy_floor'] = None if found is None else {'changes': found[0], 'exact': found[1]}
        for objective in ('co2', 'ef', 'cost'):
            for k in STEPS:
                req = replace(base, objective=objective, max_changes=k)
                plan = solve(foods, req)
                row = {'objective': objective, 'max_changes': k, 'status': plan.status, 'solver': plan.solver,
                       'gap': None if plan.gap is None else round(plan.gap, 4),
                       'seconds': round(plan.solve_seconds, 1)}
                if plan.status in ('optimal', 'feasible'):
                    row.update(changes=plan.changes, deviation=round(plan.deviation, 2),
                               **describe(foods, plan.items, req, usual_items))
                entry['plans'].append(row)
                print(persona, objective, k, plan.status, plan.solver, plan.gap, f'{plan.solve_seconds:.1f}s', flush=True)
        for pattern in ('flexitarian', 'vegetarian'):
            req = replace(base, pattern=pattern, objective='co2', max_changes=None)
            plan = solve(foods, req)
            row = {'objective': 'co2', 'pattern': pattern, 'max_changes': None, 'status': plan.status}
            if plan.status in ('optimal', 'feasible'):
                row.update(changes=plan.changes, **describe(foods, plan.items, req, usual_items))
            entry['plans'].append(row)
        results['personas'][persona] = entry
    results['seconds'] = round(time.time() - started)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'planner_results.json').write_text(json.dumps(results, indent=2) + '\n')
    lines = ['| Usual week | Objective | Changes allowed | Changes | kg CO2e/week | Saving 90 % interval | '
             'EUR/week | Water m³ | Land Pt | MAR % | Solved |', '|' + '---|' * 11]
    for persona, entry in results['personas'].items():
        u = entry['usual']
        lines.append(f"| {entry['label']} | usual | – | 0 | {u['co2_kg']:.1f} | – | {u['cost_eur']:.0f} | "
                     f"{u['water_m3']:.2f} | {u['land_pt']:.0f} | {u['mar']:.0f} | – |")
        for row in entry['plans']:
            if 'pattern' in row:
                continue
            allowed = row['max_changes'] or 'any'
            if row['status'] not in ('optimal', 'feasible'):
                lines.append(f"| {entry['label']} | {row['objective']} | {allowed} | – | – | – | – | – | – | – | "
                             f"{row['status']} after {row['seconds']:.0f} s |")
                continue
            solved = (f"{row['solver']} optimal" if row['status'] == 'optimal' else
                      f"{row['solver']}, gap {100 * row['gap']:.1f} %" if row.get('gap') is not None else
                      f"{row['solver']}, fallback")
            lines.append(f"| {entry['label']} | {row['objective']} | {allowed} | {row['changes']} | "
                         f"{row['co2_kg']:.1f} | {row['saving_p05']:.1f}–{row['saving_p95']:.1f} | "
                         f"{row['cost_eur']:.0f} | {row['water_m3']:.2f} | {row['land_pt']:.0f} | {row['mar']:.0f} | "
                         f"{solved}, {row['seconds']:.0f} s |")
    (OUT / 'planner_results.md').write_text('\n'.join(lines) + '\n')
    print(f"done in {results['seconds']} s")


if __name__ == '__main__':
    main()
