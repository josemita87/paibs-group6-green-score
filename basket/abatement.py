"""A marginal abatement cost curve (MACC) for one person's week.

Climate economics ranks mitigation options by cost per tonne of CO2e avoided and
by how much each can avoid. Applied to a diet, an *option* is a food replacement
the optimizer made, aggregated over the week (beef steak -> lentils, twice).
Its cost is the change in the weekly food bill; its abatement is the kg CO2e
saved; options with a negative cost save money and CO2 at once.

Pairing rule: plan and usual week are compared slot by slot. A complete dish and
the protein of a composed meal are the same *main*, so "steak + fries" becoming
"lentil curry" is a main replacement (steak -> curry) plus a dropped side (fries).
Changes of portion size on foods that stay are pooled in one option. The options
add up exactly to the difference between the two weeks.

Options that *add* CO2 are usually the ones that fix a nutrient gap (adding a
yogurt for calcium); they are kept and labelled, because a plan that only cuts
emissions would not be adequate.
"""
from __future__ import annotations

from collections import defaultdict

WEEKS_PER_YEAR = 52


def _slot(slot: str) -> str:
    return 'main' if slot in ('protein', 'dish') else slot


def _values(foods, code, grams, country):
    if not code or not grams:
        return 0.0, 0.0
    f = foods.rows[code]
    return f['co2_kg'] * grams / 1000, foods.price(f, country) * grams / 1000


def measures(foods, before: list[dict], after: list[dict], country: str | None = None) -> list[dict]:
    """Aggregated replacement options, sorted by EUR per kg CO2e saved (cheapest first)."""
    def by_slot(items):
        out = {}
        for it in items:
            out[(it['day'], it['meal'], _slot(it['slot']))] = (it['code'], it['grams'])
        return out

    b, a = by_slot(before), by_slot(after)
    options = defaultdict(lambda: {'co2_saved_kg': 0.0, 'extra_cost_eur': 0.0, 'occurrences': 0,
                                   'from_grams': 0.0, 'to_grams': 0.0, 'meals': []})
    for key in sorted(set(b) | set(a)):
        (fc, fg), (tc, tg) = b.get(key, (None, 0.0)), a.get(key, (None, 0.0))
        co2_b, cost_b = _values(foods, fc, fg, country)
        co2_a, cost_a = _values(foods, tc, tg, country)
        kind = 'portion' if fc == tc else 'swap' if fc and tc else 'add' if tc else 'drop'
        option_key = ('portion',) if kind == 'portion' else (kind, fc, tc)
        o = options[option_key]
        o['co2_saved_kg'] += co2_b - co2_a
        o['extra_cost_eur'] += cost_a - cost_b
        if kind != 'portion':
            o['occurrences'] += 1
            o['from_grams'] += fg
            o['to_grams'] += tg
            o['meals'].append(f'{key[0]} {key[1]}')
        o.update(kind=kind, from_code=fc if kind != 'portion' else None, to_code=tc if kind != 'portion' else None)
    out = []
    for o in options.values():
        if abs(o['co2_saved_kg']) < 1e-6 and abs(o['extra_cost_eur']) < 1e-6:
            continue
        name = lambda c: foods.rows[c]['name_en'] if c else None  # noqa: E731
        o['from_name'], o['to_name'] = name(o['from_code']), name(o['to_code'])
        o['label'] = {'portion': 'Portion sizes of foods that stay',
                      'swap': f"{o['from_name']} → {o['to_name']}",
                      'add': f"Add {o['to_name']}",
                      'drop': f"Drop {o['from_name']}"}[o['kind']]
        o['co2_saved_kg_year'] = o['co2_saved_kg'] * WEEKS_PER_YEAR
        o['eur_per_kg_saved'] = (o['extra_cost_eur'] / o['co2_saved_kg']) if o['co2_saved_kg'] > 1e-6 else None
        out.append(o)
    saving = sorted((o for o in out if o['co2_saved_kg'] > 1e-6), key=lambda o: o['eur_per_kg_saved'])
    adding = sorted((o for o in out if o['co2_saved_kg'] <= 1e-6), key=lambda o: o['co2_saved_kg'])
    return saving + adding


def curve(options: list[dict]) -> list[dict]:
    """Bars of the MACC: x from cumulative abatement (kg CO2e per year), height EUR per kg."""
    x = 0.0
    bars = []
    for o in options:
        if o['co2_saved_kg'] <= 1e-6:
            continue
        width = o['co2_saved_kg_year']
        bars.append({'label': o['label'], 'x0': x, 'x1': x + width, 'eur_per_kg': o['eur_per_kg_saved'],
                     'eur_per_tonne': o['eur_per_kg_saved'] * 1000, 'kg_year': width})
        x += width
    return bars
