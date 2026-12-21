"""How sure is a CO2 saving? A Monte Carlo over two sources of uncertainty.

An Agribalyse value is a point estimate. Two things make it uncertain, and they
behave differently when two diets are compared:

1. **Data quality** of the food's own inventory. Agribalyse rates it with a DQR
   (1 very good to 5 very poor). We assume a log-normal spread of 0.1 per DQR point
   (``basket/foods.py:dqr_sigma``), drawn independently for every food.
2. **Database disagreement** for the farm commodity behind the food. For every
   commodity with a like-for-like Agribalyse food, we compare Agribalyse (France)
   with Poore & Nemecek (2018, global). The shift shared by all commodities is
   removed, because it cancels in a comparison; what is left is a commodity
   factor (``sigma_db``) drawn *once per commodity per draw* and shared by every
   food made from it.

The second source is what makes the analysis informative: swapping one beef dish
for another leaves the beef factor in both diets, so the saving is robust; swapping
beef for lentils exposes the saving to both commodity factors. Each draw uses the
same random numbers for the usual week and the plan (common random numbers), so
the distribution is that of the *difference*, not of two independent totals.

The value at each draw is ``co2 * exp(sigma_db * Z_commodity + sigma_dqr * e_food)``
(median-preserving). The two spreads are modelling assumptions documented in
``docs/MEAL_PLANNER.md``; the output says how robust a saving is to them, not the
true error of Agribalyse.
"""
from __future__ import annotations

import numpy as np

DRAWS = 4000


def _factors(foods, codes, draws: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    groups = sorted({foods.rows[c]['uncertainty_group'] for c in codes})
    z = dict(zip(groups, rng.standard_normal((len(groups), draws))))
    out = {}
    for code in sorted(codes):
        f = foods.rows[code]
        out[code] = np.exp(f['sigma_db'] * z[f['uncertainty_group']]
                           + f['sigma_dqr'] * rng.standard_normal(draws))
    return out


def _totals(foods, items, factors) -> np.ndarray:
    total = 0.0
    for it in items:
        total = total + foods.rows[it['code']]['co2_kg'] * it['grams'] / 1000 * factors[it['code']]
    return np.asarray(total)


def summary(values: np.ndarray) -> dict:
    return {'median': float(np.median(values)), 'mean': float(np.mean(values)),
            'p05': float(np.percentile(values, 5)), 'p95': float(np.percentile(values, 95))}


def compare(foods, before: list[dict], after: list[dict], draws: int = DRAWS, seed: int = 0,
            measures: list[dict] | None = None) -> dict:
    """Distribution of the weekly saving (before - after) and of each measure's saving."""
    codes = {it['code'] for it in before} | {it['code'] for it in after}
    for m in measures or ():
        codes |= {c for c in (m.get('from_code'), m.get('to_code')) if c}
    factors = _factors(foods, codes, draws, seed)
    b, a = _totals(foods, before, factors), _totals(foods, after, factors)
    saving = b - a
    out = {
        'draws': draws,
        'before': summary(b),
        'after': summary(a),
        'saving': summary(saving),
        'probability_saving': float(np.mean(saving > 0)),
        'saving_samples': saving[:: max(1, draws // 1000)].tolist(),
    }
    if measures:
        robust = []
        for m in measures:
            if m.get('kind') == 'portion':
                robust.append({'probability_saving': None})
                continue
            s = 0.0
            for code, grams, sign in ((m.get('from_code'), m.get('from_grams', 0), 1),
                                      (m.get('to_code'), m.get('to_grams', 0), -1)):
                if code:
                    s = s + sign * foods.rows[code]['co2_kg'] * grams / 1000 * factors[code]
            s = np.asarray(s)
            robust.append({'probability_saving': float(np.mean(s > 0)) if np.ndim(s) else float(s > 0),
                           **({'p05': float(np.percentile(s, 5)), 'p95': float(np.percentile(s, 95))}
                              if np.ndim(s) else {})})
        out['measures'] = robust
    return out


DQR_LABEL = 'data quality (DQR)'


def contributions(foods, before: list[dict], after: list[dict], draws: int = 2000, seed: int = 0) -> list[dict]:
    """What drives the spread of the saving (first-order variance shares).

    Each share recomputes the saving with one source random and everything else at
    its median: one share per commodity group, and one for the per-food DQR draws.
    The divisor is the variance of the full saving, the same spread ``compare``
    reports, so the shares are comparable with it and sum to less than 1: the
    interactions between sources are left out.
    """
    codes = {it['code'] for it in before} | {it['code'] for it in after}
    groups = sorted({foods.rows[c]['uncertainty_group'] for c in codes})
    rng = np.random.default_rng(seed)
    z = dict(zip(groups, rng.standard_normal((len(groups), draws))))
    e = {code: rng.standard_normal(draws) for code in sorted(codes)}

    def saving_with(active, dqr):
        def factor(code):
            f = foods.rows[code]
            power = f['sigma_db'] * z[f['uncertainty_group']] if f['uncertainty_group'] in active else 0.0
            if dqr:
                power = power + f['sigma_dqr'] * e[code]
            return np.exp(power)
        s = 0.0
        for items, sign in ((before, 1), (after, -1)):
            for it in items:
                s = s + sign * foods.rows[it['code']]['co2_kg'] * it['grams'] / 1000 * factor(it['code'])
        return np.asarray(s)

    total = float(np.var(saving_with(set(groups), True))) or 1e-12
    shares = [{'group': g, 'share': float(np.var(saving_with({g}, False))) / total} for g in groups]
    shares.append({'group': DQR_LABEL, 'share': float(np.var(saving_with(set(), True))) / total})
    return sorted((s for s in shares if s['share'] > 0.005), key=lambda s: -s['share'])
