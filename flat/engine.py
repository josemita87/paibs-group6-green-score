"""Shared recipe selection and pack purchasing. All currency inputs are integer cents."""

from collections import Counter
from math import ceil, sqrt
from typing import Annotated, Literal

from ortools.sat.python import cp_model
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .catalog import ALLERGENS, FIELDS, SEASONS, STOCK, catalog, store_items
from .learning import scores
from .outlook import MAPPING, outlook

# Deterministic search budgets, not wall-clock seconds: the same request must give
# the same week on any machine. A wall-clock limit cuts the search wherever the load
# of the moment happens to leave it, which makes the result irreproducible.
SEARCH_BUDGET = 3.0
ROTA_BUDGET = 0.4

Cents = Annotated[int, Field(strict=True, ge=0, le=1000000)]
Slot = Annotated[int, Field(ge=0, lt=21)]
SHARES = (26, 37, 37)


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Member(Model):
    name: str = Field(min_length=1, max_length=32)
    diet: Literal["Any", "Vegan", "Vegetarian", "Pescatarian", "No pork", "Halal*"] = (
        "Any"
    )
    mode: Literal["Just eat well", "I track", "Specific needs"] = "Just eat well"
    avoid: set[str] = Field(default_factory=set)
    dislikes: set[str] = Field(default_factory=set)
    away: set[Slot] = Field(default_factory=set)
    off: set[Slot] = Field(default_factory=set)
    ratings: dict[str, Literal[-1, 1]] = Field(default_factory=dict)
    limits: dict[str, Annotated[float, Field(gt=0, le=10000)]] = Field(
        default_factory=dict
    )
    minutes: int = Field(default=60, ge=1, le=180)
    budget: Cents | None = None

    @model_validator(mode="after")
    def check(self):
        if (
            self.avoid - set(ALLERGENS)
            or self.dislikes - STOCK.keys()
            or self.ratings.keys() - catalog()["recipes"].keys()
            or self.limits.keys() - FIELDS.keys()
        ):
            raise ValueError("Unknown exclusion, rating or target")
        return self


class Week(Model):
    store: Literal["Research", "DIA", "Carrefour"] = "Research"
    members: list[Member] = Field(min_length=2, max_length=6)
    pantry: dict[str, Cents] = Field(default_factory=dict)
    prices: dict[str, Annotated[int, Field(strict=True, gt=0, le=100000)]] = Field(
        default_factory=dict
    )
    locks: dict[Slot, str] = Field(default_factory=dict)
    cap: int = Field(default=27, ge=1, le=27)
    budget: Cents | None = None
    strategy: Literal[
        "balanced",
        "cost",
        "carbon",
        "time",
        "season",
        "rescue",
        "robust",
        "fair",
        "outlook",
    ] = "balanced"
    replay: str = Field(default="next", max_length=7)
    shock_pct: int = Field(default=30, ge=0, le=100, strict=True)
    shock_count: int = Field(default=3, ge=0, le=27, strict=True)
    month: int | None = Field(default=None, ge=1, le=12)
    use_by: dict[str, Annotated[int, Field(ge=0, le=6)]] = Field(default_factory=dict)
    reference: dict[Slot, str] = Field(default_factory=dict)
    max_changes: int = Field(default=21, ge=0, le=21)
    green: int = Field(default=0, ge=0, le=5)

    @model_validator(mode="after")
    def check(self):
        if len({m.name.casefold() for m in self.members}) != len(self.members):
            raise ValueError("Choose distinct names")
        if (self.pantry.keys() | self.prices.keys()) - STOCK.keys() or set(
            self.locks.values()
        ) - catalog()["recipes"].keys():
            raise ValueError("Unknown product or recipe")
        occupied = {s for s in range(21) if any(s not in m.away for m in self.members)}
        if (self.reference or self.max_changes < 21) and (
            self.reference.keys() != occupied
            or set(self.reference.values()) - catalog()["recipes"].keys()
        ):
            raise ValueError(
                "Reference must cover every occupied meal with known recipes"
            )
        if (
            self.strategy in ("season", "rescue", "robust", "fair", "outlook")
            and not self.reference
        ):
            raise ValueError("Provide the original menu for a no-extra-spend search")
        if self.replay != "next" and (
            self.strategy != "outlook" or self.replay not in outlook()["dates"]
        ):
            raise ValueError("Choose a supported replay month")
        if self.strategy == "season" and self.month is None:
            raise ValueError("Choose a calendar month")
        if self.strategy == "rescue" and not self.use_by:
            raise ValueError("Choose at least one pantry item")
        if any(not self.pantry.get(n) for n in self.use_by):
            raise ValueError("Only set priorities for ingredients in stock")
        return self


def preference(person, key, book):
    """Signed cosine similarity over binary ingredient vectors."""
    a = book[key]["parts"].keys()
    signals = []
    for other, vote in person.ratings.items():
        b = book[other]["parts"].keys()
        signals.append((vote * len(a & b) / sqrt(len(a) * len(b)), other))
    score = sum(x for x, _ in signals) / sqrt(max(1, len(signals)))
    best = max(signals, default=(0, ""))
    return round(100 * score), (
        "Like your pick · " + book[best[1]]["title"]
        if best[0] > 0
        else "Fits your shared preferences"
    )


def recommendations(person):
    """Use ingredient similarity for sparse profiles, then learn a personal ranking."""
    data = catalog()
    book = data["recipes"]
    if len(person.ratings) < 4:
        return {k: preference(person, k, book) for k in book}
    estimates = scores(person.ratings, data)
    result = {}
    for key, score in estimates.items():
        if key in person.ratings:
            result[key] = (
                100 * person.ratings[key],
                "Previously liked" if person.ratings[key] > 0 else "Previously passed",
            )
        else:
            result[key] = (
                round(100 * score),
                "Learned from your ratings using protein, fat and carbs per 100 g",
            )
    return result


def portion(recipe, person, s, items):
    base = recipe["parts"]
    kcal = sum(g * items[n]["nutrients"]["kcal"] / 100 for n, g in base.items())
    scale = person.limits.get("kcal", 2000) * SHARES[s % 3] / 100 / kcal
    if not 0.45 <= scale <= 1.85:
        return None
    grams = {n: round(g * scale) for n, g in base.items()}
    values = {
        f: round(sum(g * items[n]["nutrients"][f] for n, g in grams.items()) * 10)
        for f in FIELDS
    }
    return grams, values


def eligible(person, r, s):
    banned = {
        "Vegan": {"Meat", "Eggs", "Milk", "Fish"},
        "Vegetarian": {"Meat", "Fish"},
        "Pescatarian": {"Meat"},
        "Halal*": {"Meat"},
    }.get(person.diet, set())
    return not (
        (banned | person.avoid).intersection(r["flags"])
        or person.dislikes.intersection(r["parts"])
        or (s < 15 and r["minutes"] > person.minutes)
    )


def exposure(purchases, req):
    """Adversary picks product lines, with increases rounded once per pack."""
    impacts = sorted(
        (
            (packs * ((price * req.shock_pct + 50) // 100), name)
            for name, packs, price in purchases
        ),
        reverse=True,
    )
    return {name: cents for cents, name in impacts[: req.shock_count] if cents}


def market_goal(model, req, choices, items, price, checkout, repeats):
    """Rebuild the reference cost from eligible plates, independently of client totals."""
    baseline = Counter()
    peak = []
    produce = []
    early = {name: [] for name in req.use_by}
    for slot, options in choices.items():
        found = False
        for key, x, plates, _ in options:
            original = key == req.reference[slot]
            found |= original
            amounts = Counter()
            for grams, _ in plates.values():
                amounts.update(grams)
            if original:
                baseline.update(amounts)
            for n, g in amounts.items():
                if n in SEASONS:
                    produce.append(g * x)
                    if req.month and SEASONS[n][1][req.month - 1] == "X":
                        peak.append(g * x)
                if n in early and slot // 3 <= req.use_by[n]:
                    early[n].append(g * x)
        if not found:
            raise ValueError(
                "Original menu no longer matches profiles. Rebuild the week."
            )
    original_cost = sum(
        price[n] * max(0, ceil((g - req.pantry.get(n, 0)) / items[n]["pack"]))
        for n, g in baseline.items()
    )
    model.add(sum(checkout) <= original_cost)
    counts = Counter(req.reference.values())
    for key, xs in repeats.items():
        model.add(sum(xs) <= max(2, counts[key]))
    if req.strategy == "robust":
        purchases = [
            (n, max(0, ceil((g - req.pantry.get(n, 0)) / items[n]["pack"])), price[n])
            for n, g in baseline.items()
        ]
        return exposure(purchases, req), original_cost
    if req.strategy == "season":
        model.add(sum(produce) >= sum(baseline[n] for n in SEASONS))
        return sum(peak), original_cost
    credited = []
    for n, terms in early.items():
        grams = model.new_int_var(0, req.pantry[n], "used_" + n)
        model.add_min_equality(grams, [sum(terms), req.pantry[n]])
        credited.append(grams)
    return sum(credited), original_cost


def fair_goal(model, req, choices, changes):
    """Maximise the lowest share of liked meals, protecting each diner's votes."""
    floor = model.new_int_var(0, 10000, "liked_share")
    gains = []
    eligible_count = 0
    for i, member in enumerate(req.members):
        slots = [s for s in choices if s not in member.away]
        if not slots:
            continue
        for sign in (1, -1):
            voted = {key for key, v in member.ratings.items() if v == sign}
            count = sum(x for s in slots for key, x, _, _ in choices[s] if key in voted)
            before = sum(req.reference[s] in voted for s in slots)
            model.add(sign * (count - before) >= 0)
            gains.append(sign * (count - before))
            if sign == 1 and voted:
                eligible_count += 1
                model.add(floor * len(slots) <= count * 10000)
    if not eligible_count:
        raise ValueError("Like a dish in Tastes for someone eating at home first.")
    # At most 126 plates can each go from pass to like, and at most 21 swaps.
    model.maximize((floor * 253 + sum(gains)) * 22 - sum(changes))


def schedule(meals, people, book):
    """Improve on the count-based rota for a fixed menu, keeping it on timeout."""
    model = cp_model.CpModel()
    minutes = [[] for _ in people]
    assignments = []
    original = [0] * len(people)
    switches = []
    for m in meals:
        if m["cook"] is None:
            continue
        duration = book[m["key"]]["minutes"]
        original[m["cook"]] += duration
        options = {}
        for i in m["plates"]:
            if m["slot"] in people[i].off:
                continue
            x = model.new_bool_var(f"cook_{m['slot']}_{i}")
            options[i] = x
            minutes[i].append(duration * x)
            model.add_hint(x, int(i == m["cook"]))
            if i != m["cook"]:
                switches.append(x)
        model.add_exactly_one(list(options.values()))
        assignments.append((m, options))
    peak = model.new_int_var(0, max(original), "peak")
    for terms in minutes:
        model.add(sum(terms) <= peak)
    model.minimize(22 * peak + sum(switches))
    solver = cp_model.CpSolver()
    solver.parameters.max_deterministic_time = ROTA_BUDGET
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) and solver.value(peak) < max(
        original
    ):
        for m, options in assignments:
            m["cook"] = next(i for i, x in options.items() if solver.value(x))
    final = [0] * len(people)
    for m in meals:
        if m["cook"] is not None:
            final[m["cook"]] += book[m["key"]]["minutes"]
    return {
        "before": original,
        "after": final,
        "optimal": status == cp_model.OPTIMAL,
        "unassigned": [m["slot"] for m in meals if m["cook"] is None],
    }


def plan(req: Week):
    items, book = store_items(req.store), catalog()["recipes"]
    price = {n: req.prices.get(n, item["cents"]) for n, item in items.items()}
    people = req.members
    predictions = [recommendations(person) for person in people]
    model = cp_model.CpModel()
    choices = {}
    use = {n: [] for n in items}
    objective = []
    costs = [[] for p in people]
    nutrients = {}
    repeats = {}
    for s in range(21):
        home = [i for i, p in enumerate(people) if s not in p.away]
        if not home:
            if s in req.locks:
                raise ValueError("Unlock the meal with no diners")
            continue
        options = []
        for key, r in book.items():
            if (s % 3 == 0) != (r["kind"] == "B"):
                continue
            if not all(eligible(people[i], r, s) for i in home):
                continue
            portions = {i: portion(r, people[i], s, items) for i in home}
            if not all(portions.values()):
                continue
            x = model.new_bool_var(f"{s}-{key}")
            repeats.setdefault(key, []).append(x)
            taste = {i: predictions[i][key] for i in home}
            options.append((key, x, portions, taste))
            for i, (grams, values) in portions.items():
                objective.append(-taste[i][0] * x)
                for n, g in grams.items():
                    use[n].append(g * x)
                    costs[i].append(ceil(g * price[n] * 1000 / items[n]["pack"]) * x)
                    objective.append(round(g * items[n]["co2"] * req.green * 0.025) * x)
                for f, v in values.items():
                    nutrients.setdefault((s // 3, i, f), []).append(v * x)
        if not options:
            raise ValueError(
                f"No compatible dish on day {s // 3 + 1} at {('breakfast', 'lunch', 'dinner')[s % 3]}. Check locks, time, portions and attendance. Exclusions were kept."
            )
        if s in req.locks:
            model.add(sum(o[1] for o in options if o[0] == req.locks[s]) == 1)
        model.add_exactly_one(o[1] for o in options)
        choices[s] = options
    if not choices:
        raise ValueError("Everyone is away. Add a meal at home.")
    for key, xs in repeats.items():
        for threshold, weight in [(1, 100), (2, 350)]:
            extra = model.new_int_var(0, 21, "extra")
            model.add(extra >= sum(xs) - threshold)
            objective.append(extra * weight)
    for i, p in enumerate(people):
        if p.budget is not None:
            model.add(sum(costs[i]) <= p.budget * 1000)
        for day in range(7):
            share = sum(SHARES[j] for j in range(3) if day * 3 + j not in p.away)
            if not share:
                continue
            for f, t in p.limits.items():
                amount = sum(nutrients[day, i, f])
                target = t * share * 10
                if f in ("protein", "fibre"):
                    model.add(amount >= ceil(target))
                elif f in ("sugar", "salt"):
                    model.add(amount <= int(target))
                else:
                    tol = 0.02 if f == "kcal" else 0.1
                    model.add(amount >= ceil(target * (1 - tol)))
                    model.add(amount <= int(target * (1 + tol)))
    scenario = {}
    if req.strategy == "outlook":
        data = outlook()
        rates = (
            data["next"]
            if req.replay == "next"
            else data["annual"][data["dates"].index(req.replay)]
        )
        scenario = {
            n: max(1, int(c * (1 + rates[MAPPING[n]] / 100) + 0.5))
            for n, c in price.items()
        }
    projected = []
    checkout = []
    distinct = []
    increases = []
    for n, item in items.items():
        size = item["pack"]
        packs = model.new_int_var(0, 1000, n)
        buy = model.new_bool_var(n)
        need = sum(use[n]) - req.pantry.get(n, 0)
        model.add(packs * size >= need)
        model.add(packs * size <= need + size - 1).only_enforce_if(buy)
        model.add(packs >= buy)
        model.add(packs <= 1000 * buy)
        checkout.append(price[n] * packs)
        if scenario:
            projected.append(scenario[n] * packs)
        distinct.append(buy)
        if req.strategy == "robust":
            increases.append(((price[n] * req.shock_pct + 50) // 100) * packs)
    model.add(sum(distinct) <= req.cap)
    if req.budget is not None:
        model.add(sum(checkout) <= req.budget)
    # A single change counts once per shared dish, regardless of party size.
    changes = []
    carbon = []
    minutes = []
    for slot, options in choices.items():
        for key, x, portions, _ in options:
            if req.reference:
                changed = req.reference[slot] != key
                model.add_hint(x, int(not changed))
                if changed:
                    changes.append(x)
            minutes.append(book[key]["minutes"] * x)
            # kg CO2e/kg times edible grams gives grams CO2e.
            grams = sum(
                g * items[n]["co2"]
                for part, _ in portions.values()
                for n, g in part.items()
            )
            carbon.append(round(grams * 1000) * x)
    model.add(sum(changes) <= req.max_changes)
    targets = {"cost": sum(checkout), "carbon": sum(carbon), "time": sum(minutes)}
    market = req.strategy in ("season", "rescue")
    if market or req.strategy in ("robust", "fair", "outlook"):
        benefit, original_cost = market_goal(
            model, req, choices, items, price, checkout, repeats
        )
    if req.strategy == "robust":
        # Sum of the k largest increases = min_t k*t + sum(max(0, increase-t)).
        # Max line cost is 1000 packs times 100000 cents.
        threshold = model.new_int_var(0, 100000000, "threshold")
        excess = []
        for increase in increases:
            over = model.new_int_var(0, 100000000, "excess")
            model.add(over >= increase - threshold)
            excess.append(over)
        targets["robust"] = sum(checkout) + req.shock_count * threshold + sum(excess)
    if scenario:
        targets["outlook"] = sum(projected)
    if market:
        model.maximize(22 * benefit - sum(changes))
    elif req.strategy == "fair":
        fair_goal(model, req, choices, changes)
    elif req.strategy == "balanced":
        model.minimize(sum(checkout) + sum(objective) + 10 * sum(distinct))
    else:
        # Lexicographic minimisation: at most 21 changes, so one objective unit always wins.
        model.minimize(22 * targets[req.strategy] + sum(changes))
    solver = cp_model.CpSolver()
    solver.parameters.max_deterministic_time = SEARCH_BUDGET
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError(
            "No feasible plan within the search budget. Review budgets, locks, product cap and nutrition; a repeat of the same request gives the same answer."
            if status == cp_model.UNKNOWN
            else "No plan meets the combined limits. Check budgets, locks, product cap and nutrition."
        )
    usage = {n: [0] * len(people) for n in items}
    rota = Counter()
    meals = []
    for s, opts in choices.items():
        key, _, portions, taste = next(o for o in opts if solver.value(o[1]))
        available = [i for i in portions if s not in people[i].off]
        cook = min(available, key=lambda i: (rota[i], i), default=None)
        if cook is not None:
            rota[cook] += 1
        plates = {}
        for i, (grams, values) in portions.items():
            for n, g in grams.items():
                usage[n][i] += g
            plates[i] = {
                "grams": grams,
                "nutrients": {f: v / 1000 for f, v in values.items()},
                "reason": taste[i][1],
            }
        ranked = sorted(
            (o for o in opts if o[0] != key),
            key=lambda o: -sum(v[0] for v in o[3].values()),
        )
        swaps = [{"key": k, "reason": max(t.values())[1]} for k, _, _, t in ranked[:3]]
        meals.append(
            {"slot": s, "key": key, "plates": plates, "cook": cook, "swaps": swaps}
        )
    lines = []
    separate = 0
    for n, grams in usage.items():
        total = sum(grams)
        if not total:
            continue
        size = items[n]["pack"]
        have = req.pantry.get(n, 0)
        packs = max(0, ceil((total - have) / size))
        # Allocate pantry in member order for a reproducible separate-shopping comparison.
        remaining = have
        for g in grams:
            separate += max(0, ceil((g - remaining) / size)) * price[n]
            remaining = max(0, remaining - g)
        lines.append(
            {
                "name": n,
                "grams": grams,
                "packs": packs,
                "left": have + packs * size - total,
                "cents": packs * price[n],
                "price": price[n],
                "pack": size,
                "source": "Override"
                if n in req.prices
                else req.store
                if "url" in items[n]
                else "Research",
                "co2": total * items[n]["co2"] / 1000,
            }
        )
    risk = None
    if req.strategy == "robust":
        # Recompute exact exposure even if the solver returned an early incumbent.
        impacted = exposure([(l["name"], l["packs"], l["price"]) for l in lines], req)
        risk = {
            "original": original_cost,
            "original_worst": original_cost + sum(benefit.values()),
            "worst": sum(l["cents"] for l in lines) + sum(impacted.values()),
            "impacts": impacted,
            "before": benefit,
            "count": req.shock_count,
            "pct": req.shock_pct,
        }
    return {
        "rota": schedule(meals, people, book),
        "risk": risk,
        "projected": sum(l["packs"] * scenario[l["name"]] for l in lines)
        if scenario
        else None,
        "replay": req.replay if scenario else None,
        "strategy": req.strategy,
        "store": req.store,
        "market": {
            "grams": solver.value(benefit),
            "original_cents": original_cost,
            "month": req.month,
            "use_by": req.use_by,
            "upper_grams": (round(solver.best_objective_bound) + 21) // 22,
        }
        if market
        else None,
        "changed": solver.value(sum(changes)),
        "minutes": solver.value(sum(minutes)),
        "distinct_recipes": len({m["key"] for m in meals}),
        "lower_bound": (
            max(0, int(solver.best_objective_bound) // 22)
            if req.strategy in targets
            else None
        ),
        "meals": meals,
        "lines": sorted(lines, key=lambda l: items[l["name"]]["aisle"]),
        "total": sum(l["cents"] for l in lines),
        "separate": separate,
        "optimal": status == cp_model.OPTIMAL,
    }
