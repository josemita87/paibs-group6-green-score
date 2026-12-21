"""Regression checks for the household extension, using the real food table."""

import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from flat.catalog import OFFERS, catalog, store_items
from flat.engine import Member, Week, plan, preference

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


def breakfast(**kwargs):
    return Member(name="A", away=set(range(1, 21)), **kwargs)


class HouseholdTests(unittest.TestCase):
    def test_hicp_walk_forward(self):
        from flat.outlook import DATA, MAPPING, forecast, outlook

        levels = np.loadtxt(DATA.splitlines())
        self.assertEqual(levels.shape, (371, 8))
        self.assertTrue((levels > 0).all())
        np.testing.assert_allclose(levels[-23:-11].mean(axis=0), 10000, atol=1)
        self.assertEqual(MAPPING.keys(), catalog()["items"].keys())
        d = outlook()
        self.assertEqual(
            (d["dates"][0], d["dates"][-1], d["target"]),
            ("2021-12", "2026-11", "2026-12"),
        )
        np.testing.assert_allclose(d["model"][0], forecast(levels[:-60]))
        np.testing.assert_allclose(d["model"][-1], forecast(levels[:-1]))
        np.testing.assert_allclose(
            d["seasonal"][0], 100 * (levels[-72] / levels[-73] - 1)
        )
        np.testing.assert_allclose(
            d["annual"][-1], 100 * (levels[-1] / levels[-13] - 1)
        )
        np.testing.assert_allclose(
            d["pooled"], [1.0090454, 1.3801006, 1.5799898], atol=1e-6
        )
        np.testing.assert_allclose(forecast(np.ones((48, 8))), 0)

    def test_outlook_replay_and_caps(self):
        from flat.outlook import DATA, MAPPING

        levels = np.loadtxt(DATA.splitlines())
        reference = {0: "toast", 1: "pulse", 2: "chilli"}
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        args = {
            "members": members,
            "strategy": "outlook",
            "reference": reference,
            "replay": "2023-02",
        }
        i = 12 * (2023 - 1996) + 1
        for changes, expected in [(0, 2413), (1, 2196)]:
            p = plan(Week(**args, max_changes=changes))
            self.assertLessEqual(p["total"], 1999)
            self.assertLessEqual(p["changed"], changes)
            self.assertEqual(p["projected"], expected)
            self.assertEqual(p["lower_bound"], expected)
            total = 0
            for line in p["lines"]:
                g = MAPPING[line["name"]]
                total += line["packs"] * int(
                    line["price"] * levels[i, g] / levels[i - 12, g] + 0.5
                )
            self.assertEqual(total, expected)
        self.assertEqual(plan(Week(**args, locks=reference))["projected"], 2413)
        for override in [
            {"reference": {}},
            {"replay": "2031-02"},
            {"replay": "2023-13"},
        ]:
            with self.assertRaises(ValueError):
                Week(**(args | override))

    def test_catalog(self):
        data = catalog()
        self.assertEqual(len(data["recipes"]), 28)
        self.assertEqual(len(data["items"]), 27)
        self.assertEqual(len(data["allergens"]), 14)
        for item in data["items"].values():
            self.assertTrue(
                all(v is not None and v >= 0 for v in item["nutrients"].values())
            )
            self.assertGreater(item["cents"], 0)

    def test_store_quotes(self):
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        for store, expected in [("DIA", 1958), ("Carrefour", 2031), ("Research", 2559)]:
            result = plan(
                Week(
                    members=members,
                    locks={0: "sunrise", 1: "pulse", 2: "chilli"},
                    store=store,
                )
            )
            self.assertEqual(result["total"], expected)
        self.assertEqual(store_items("DIA")["yogurt"]["pack"], 750)
        self.assertEqual(store_items("Research")["yogurt"]["pack"], 500)
        self.assertEqual(len(OFFERS["DIA"].keys() & OFFERS["Carrefour"].keys()), 10)
        for offers in OFFERS.values():
            for key, offer in offers.items():
                self.assertIn(key, catalog()["items"])
                self.assertTrue(offer["url"].startswith("https://"))
                self.assertGreater(min(offer["pack"], offer["cents"]), 0)

    def test_ranking_ties_and_perfect_order(self):
        from flat.learning import metric

        y = np.array([1, -1] * 10)
        np.testing.assert_allclose(metric(y, y), [1, 1])
        np.testing.assert_allclose(metric(y, np.zeros(20)), [0.5, 0.5])
        np.testing.assert_allclose(metric(y, -y), [0, 0])

    def test_model_and_data_integrity(self):
        from flat.learning import load, predict

        x = [[10, 20, 1], [1, 1, 80]]
        a, b = predict(x, [1, -1], x)
        self.assertGreater(a, 0)
        self.assertLess(b, 0)
        with self.assertRaises(ValueError):
            load(b"changed input")

    def test_fixed_pack_comparison(self):
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        result = plan(
            Week(members=members, locks={0: "sunrise", 1: "pulse", 2: "chilli"})
        )
        self.assertEqual((result["total"], result["separate"]), (2559, 4248))
        self.assertAlmostEqual(sum(line["co2"] for line in result["lines"]), 3.064326)

    def test_decisions_against_exhaustive_search(self):
        # Independent arithmetic and enumeration, without calling the planner for each alternative.
        from collections import Counter
        from itertools import combinations, product
        from math import ceil

        data = catalog()
        book, items = data["recipes"], data["items"]
        reference = {0: "sunrise", 1: "pulse", 2: "chilli"}
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        possibilities = []
        breakfast_keys = [k for k, r in book.items() if r["kind"] == "B"]
        mains = [k for k, r in book.items() if r["kind"] == "M"]
        for menu in product(breakfast_keys, mains, mains):
            changes = sum(k != reference[i] for i, k in enumerate(menu))
            if changes > 1:
                continue
            grams = Counter()
            carbon = minutes = 0
            for key, energy in zip(menu, [520, 740, 740]):
                parts = book[key]["parts"]
                kcal = sum(
                    g * items[n]["nutrients"]["kcal"] / 100 for n, g in parts.items()
                )
                scaled = {n: 2 * round(g * (energy / kcal)) for n, g in parts.items()}
                grams.update(scaled)
                carbon += round(
                    sum(g * items[n]["co2"] for n, g in scaled.items()) * 1000
                )
                minutes += book[key]["minutes"]
            cost = sum(
                ceil(g / items[n]["pack"]) * items[n]["cents"] for n, g in grams.items()
            )
            # Independent adversary enumerates every pair instead of using the solver threshold.
            increases = [
                ceil(g / items[n]["pack"]) * ((3 * items[n]["cents"] + 5) // 10)
                for n, g in grams.items()
            ]
            worst = cost + max(a + b for a, b in combinations(increases, 2))
            possibilities.append(
                {
                    "robust": worst,
                    "cost": cost,
                    "carbon": carbon,
                    "time": minutes,
                    "changes": changes,
                }
            )
        self.assertEqual(len(possibilities), 44)
        allowed = [x for x in possibilities if x["cost"] <= 2559]
        robust = plan(
            Week(
                members=members,
                reference=reference,
                strategy="robust",
                max_changes=1,
                shock_count=2,
                shock_pct=30,
            )
        )
        self.assertTrue(robust["optimal"])
        self.assertEqual(
            (robust["risk"]["worst"], robust["changed"]),
            min((x["robust"], x["changes"]) for x in allowed),
        )
        self.assertEqual((robust["total"], robust["lower_bound"]), (1999, 2250))
        self.assertEqual(min((x["cost"], x["robust"]) for x in allowed), (1994, 2281))
        for goal in ("cost", "carbon", "time"):
            result = plan(
                Week(members=members, reference=reference, strategy=goal, max_changes=1)
            )
            self.assertTrue(result["optimal"])
            optimum = min((x[goal], x["changes"]) for x in possibilities)
            self.assertEqual((result["lower_bound"], result["changed"]), optimum)
            value = {
                "cost": result["total"],
                "carbon": sum(l["co2"] for l in result["lines"]) * 1e6,
                "time": result["minutes"],
            }[goal]
            self.assertAlmostEqual(value, optimum[0], delta=1.5)

    def test_fair_menu_and_protected_votes(self):
        members = [
            Member(name=x, away=set(range(3, 21)), ratings={key: 1})
            for x, key in zip("AB", ["pulse", "toast"])
        ]
        ref = {0: "sunrise", 1: "pulse", 2: "chilli"}

        def search(**kwargs):
            return plan(
                Week(
                    members=members,
                    strategy="fair",
                    reference=ref,
                    max_changes=1,
                    **kwargs,
                )
            )

        result = search()
        self.assertTrue(result["optimal"])
        self.assertEqual(
            [m["key"] for m in result["meals"]], ["toast", "pulse", "chilli"]
        )
        self.assertEqual(result["total"], 1999)
        locked = search(locks={0: "sunrise"})
        self.assertEqual(
            [m["key"] for m in locked["meals"]], ["sunrise", "pulse", "pulse"]
        )
        members[0].ratings["toast"] = -1
        self.assertEqual(search(locks={2: "chilli"})["changed"], 0)
        members[0].ratings = {"sunrise": 1}
        self.assertEqual(search()["changed"], 0)
        for m in members:
            m.ratings = {}
        with self.assertRaisesRegex(ValueError, "Like a dish"):
            search()

    def test_cooking_minutes_against_enumeration(self):
        from itertools import product

        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        result = plan(
            Week(members=members, locks={0: "toast", 1: "pulse", 2: "chilli"})
        )
        rota = result["rota"]
        durations = [catalog()["recipes"][m["key"]]["minutes"] for m in result["meals"]]
        optimum = min(
            max(sum(t for t, j in zip(durations, a) if j == i) for i in range(2))
            for a in product(range(2), repeat=3)
        )
        self.assertTrue(rota["optimal"])
        self.assertEqual(max(rota["after"]), optimum)
        self.assertLess(optimum, max(rota["before"]))
        self.assertEqual(sum(rota["after"]), sum(durations))
        members[0].off = {0, 1}
        members[1].off = {0, 2}
        result = plan(
            Week(members=members, locks={0: "toast", 1: "pulse", 2: "chilli"})
        )
        self.assertEqual(result["rota"]["unassigned"], [0])
        self.assertEqual([m["cook"] for m in result["meals"]], [None, 1, 0])

    def test_robust_bounds_and_stock(self):
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        members[1].away.add(2)
        reference = {0: "sunrise", 1: "pulse", 2: "chilli"}
        args = {
            "members": members,
            "reference": reference,
            "store": "DIA",
            "strategy": "robust",
            "locks": {1: "pulse"},
            "pantry": {"oats": 5000},
            "prices": {"rice": 193},
            "max_changes": 0,
        }
        for k in (0, 1, 27):
            result = plan(Week(**args, shock_count=k, shock_pct=100))
            risk = result["risk"]
            self.assertEqual(
                risk["worst"],
                result["total"]
                + sum(sorted((l["cents"] for l in result["lines"]), reverse=True)[:k]),
            )
            self.assertEqual(risk["original_worst"], risk["worst"])
            self.assertEqual(risk["original"], result["total"])
            self.assertNotIn("oats", risk["impacts"])
            self.assertEqual(list(result["meals"][2]["plates"]), [0])
            self.assertEqual(result["changed"], 0)
        with self.assertRaises(ValueError):
            plan(Week(**args, budget=0))
        for invalid in [{"shock_count": 28}, {"shock_pct": -1}, {"reference": {}}]:
            with self.assertRaises(ValueError):
                Week(**(args | invalid))

    def test_comparison_respects_locks_and_change_cap(self):
        people = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        reference = {0: "sunrise", 1: "pulse", 2: "chilli"}
        for cap in (0, 1, 2):
            r = plan(
                Week(
                    members=people,
                    reference=reference,
                    max_changes=cap,
                    locks={1: "pulse"},
                    strategy="cost",
                    budget=2559,
                )
            )
            self.assertEqual(r["meals"][1]["key"], "pulse")
            self.assertLessEqual(r["total"], 2559)
            self.assertEqual(
                sum(m["key"] != reference[m["slot"]] for m in r["meals"]), r["changed"]
            )
            self.assertLessEqual(r["changed"], cap)
            if not cap:
                self.assertEqual(r["total"], 2559)

    def test_invalid_references_and_infeasible_changes(self):
        people = [breakfast(avoid={"Milk"}), Member(name="B", away=set(range(1, 21)))]
        for reference in ({}, {1: "pulse"}, {0: "unknown"}, {0: "bircher"}):
            with self.assertRaises(ValueError):
                plan(
                    Week(
                        members=people,
                        reference=reference,
                        max_changes=0,
                        strategy="time",
                    )
                )

    def test_calendar_mapping(self):
        data = catalog()
        self.assertEqual(len(data["seasons"]), 8)
        self.assertEqual(
            set(data["seasons"]),
            {n for n, item in data["items"].items() if item["aisle"] == "Produce"}
            - {"banana"},
        )
        for _, months, count in data["seasons"].values():
            self.assertEqual(len(months), 12)
            self.assertFalse(set(months) - set("XY-"))
            self.assertGreater(count, 0)
        self.assertEqual(data["seasons"]["tomato"][1][5:8], "YXX")

    def test_december_no_extra_spend(self):
        args = {
            "members": [Member(name=n, away=set(range(3, 21))) for n in "AB"],
            "reference": {0: "sunrise", 1: "pulse", 2: "chilli"},
            "month": 12,
            "strategy": "season",
            "pantry": {"chickpeas": 240},
        }
        base = plan(Week(**args, max_changes=0))
        candidate = plan(Week(**args, max_changes=1))
        self.assertEqual([r["market"]["grams"] for r in [base, candidate]], [372, 554])
        self.assertEqual(candidate["market"]["original_cents"], base["total"])
        self.assertEqual(candidate["total"], 2009)
        self.assertEqual(candidate["changed"], 1)
        self.assertEqual(candidate["market"]["upper_grams"], 554)
        for r in [base, candidate]:
            grams = sum(
                sum(line["grams"])
                for line in r["lines"]
                if line["name"] in ("carrot", "spinach", "lemon", "avocado")
            )
            self.assertEqual(grams, r["market"]["grams"])

    def test_deadlines_and_stock_caps(self):
        args = {
            "members": [Member(name=n, away=set(range(21)) - {0, 4}) for n in "AB"],
            "reference": {0: "sunrise", 4: "mezze"},
            "strategy": "rescue",
            "pantry": {"oats": 15, "chickpeas": 240},
            "max_changes": 0,
        }
        for day, expected in [(0, 15), (1, 255)]:
            p = plan(Week(**args, use_by={"oats": 0, "chickpeas": day}))
            self.assertEqual(p["market"]["grams"], expected)
            self.assertEqual(p["total"], p["market"]["original_cents"])

    def test_rescue_with_exclusions_and_locks(self):
        args = {
            "members": [
                Member(name=n, diet="Vegan", away=set(range(3, 21))) for n in "AB"
            ],
            "reference": {0: "sunrise", 1: "pulse", 2: "chilli"},
            "strategy": "rescue",
            "pantry": {"chickpeas": 240, "egg": 300},
            "use_by": {"chickpeas": 0, "egg": 0},
            "max_changes": 1,
        }
        p = plan(Week(**args, locks={0: "sunrise"}))
        self.assertEqual(p["market"]["grams"], 240)
        self.assertLessEqual(p["total"], p["market"]["original_cents"])
        self.assertEqual(p["meals"][0]["key"], "sunrise")
        self.assertNotIn("egg", [l["name"] for l in p["lines"]])

    def test_market_inputs(self):
        for opts in [
            {"strategy": "season"},
            {"strategy": "season", "month": 13},
            {"strategy": "rescue"},
            {"strategy": "rescue", "use_by": {"apple": 0}},
            {"strategy": "rescue", "use_by": {"oats": 7}, "pantry": {"oats": 100}},
        ]:
            with self.assertRaises(ValueError):
                Week(
                    members=[breakfast(), Member(name="B", away=set(range(1, 21)))],
                    reference={0: "sunrise"},
                    **opts,
                )

    def test_the_same_request_gives_the_same_week(self):
        """The search budget is deterministic, so a repeat is identical, rota included."""
        members = [
            Member(name=str(i), away={5} if i == 0 else set(), off={1}) for i in range(3)
        ]
        runs = []
        for _ in range(3):
            r = plan(Week(members=members))
            runs.append(
                (
                    r["total"],
                    tuple(m["key"] for m in r["meals"]),
                    tuple(m["cook"] for m in r["meals"]),
                    tuple(r["rota"]["after"]),
                    r["minutes"],
                )
            )
        self.assertEqual(len(set(runs)), 1)

    def test_full_week(self):
        members = [
            Member(
                name=str(i),
                diet="Vegan",
                avoid={"Nuts"},
                dislikes={"tofu"},
                away={5} if i == 0 else set(),
                off={1},
            )
            for i in range(6)
        ]
        members[1].limits = {"kcal": 2300}
        result = plan(Week(members=members))
        self.assertEqual(len(result["meals"]), 21)
        self.assertNotIn(0, result["meals"][5]["plates"])
        self.assertIsNone(result["meals"][1]["cook"])
        self.assertLessEqual(result["total"], result["separate"])
        for meal in result["meals"]:
            recipe = catalog()["recipes"][meal["key"]]
            self.assertFalse(
                {"Meat", "Milk", "Fish", "Eggs", "Nuts"}.intersection(recipe["flags"])
            )
            self.assertNotIn("tofu", recipe["parts"])
        self.assertGreater(
            sum(result["meals"][0]["plates"][1]["grams"].values()),
            sum(result["meals"][0]["plates"][0]["grams"].values()),
        )

    def test_no_relaxation(self):
        for opts in (
            {"budget": 0},
            {"cap": 1},
            {"locks": {0: "bircher"}},
            {"locks": {0: "pulse"}},
        ):
            with self.assertRaises(ValueError):
                plan(
                    Week(
                        members=[
                            breakfast(avoid={"Milk"}),
                            Member(name="B", away=set(range(21))),
                        ],
                        **opts,
                    )
                )
        for kw in (
            {"minutes": 1},
            {"limits": {"protein": 900}},
            {"limits": {"salt": 0.00001}},
            {"budget": 0},
        ):
            with self.assertRaises(ValueError):
                plan(
                    Week(
                        members=[breakfast(**kw), Member(name="B", away=set(range(21)))]
                    )
                )

    def test_pack_balance(self):
        week = Week(
            members=[breakfast(), Member(name="B", away=set(range(1, 21)))],
            locks={0: "sunrise"},
            pantry={"oats": 500},
            prices={"banana": 100},
        )
        result = plan(week)
        for l in result["lines"]:
            n = l["name"]
            self.assertEqual(
                l["left"] + sum(l["grams"]),
                week.pantry.get(n, 0) + l["packs"] * catalog()["items"][n]["pack"],
            )
            if n == "oats":
                self.assertEqual(l["packs"], 0)
            if n == "banana":
                self.assertEqual(l["cents"], 100 * l["packs"])
        self.assertGreater(
            preference(breakfast(ratings={"silk": 1}), "sunrise", catalog()["recipes"])[
                0
            ],
            0,
        )


@unittest.skipIf(TestClient is None, "needs requirements-api.txt")
class FlatApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from api.main import app

        cls.client = TestClient(app)

    def test_price_outlook_api(self):
        d = self.client.get("/flat/outlook").json()
        self.assertEqual(len(d["dates"]) * len(d["labels"]), 480)
        self.assertEqual(len(d["next"]), 8)

    def test_routes(self):
        self.assertEqual(self.client.get("/flat/").status_code, 200)
        self.assertEqual(self.client.get("/flat/assets/app.js").status_code, 200)
        self.assertEqual(
            self.client.post(
                "/flat/plan", json={"members": [{"name": "a"}, {"name": "A"}]}
            ).status_code,
            422,
        )

    def test_store_credit(self):
        bill = {
            "receipt": 100,
            "payer": 0,
            "store": "DIA",
            "lines": [{"name": "yogurt", "grams": [0, 600], "packs": 1, "cents": 100}],
        }
        result = self.client.post("/flat/settle", json=bill).json()
        self.assertEqual(result["due"], [0, 80])
        self.assertEqual(
            result["lots"]["yogurt"], [{"grams": 150, "owner": 0, "cents": 20}]
        )
        bill["store"] = "Research"
        self.assertEqual(self.client.post("/flat/settle", json=bill).status_code, 422)

    def test_recommendations(self):
        from flat.engine import eligible

        book = catalog()["recipes"]
        person = {"name": "Ada", "diet": "Vegan", "dislikes": ["rice"]}
        self.assertIsNone(
            self.client.post("/flat/recommend", json=person).json()["audit"]
        )
        person["ratings"] = dict(zip(list(book)[:6], [1, -1] * 3))
        result = self.client.post("/flat/recommend", json=person).json()
        self.assertEqual(result["method"], "Kernel ridge")
        self.assertEqual(result["audit"]["pairs"], 9)
        for k in ("learned", "ingredient"):
            self.assertTrue(0 <= result["audit"][k] <= 1)
        self.assertEqual(len(result["picks"]), 3)
        for pick in result["picks"]:
            self.assertNotIn(pick["key"], person["ratings"])
            self.assertTrue(eligible(Member(**person), book[pick["key"]], 0))

    def test_itemised_receipt(self):
        bill = {
            "receipt": 501,
            "payer": 0,
            "paid_lines": {"oats": 101},
            "lines": [
                {"name": "oats", "grams": [0, 500], "packs": 2, "cents": 200},
                {"name": "rice", "grams": [200, 0], "packs": 1, "cents": 100},
                {"name": "apple", "grams": [0, 50], "packs": 1, "cents": 200},
            ],
        }

        def settle():
            return self.client.post("/flat/settle", json=bill)

        result = settle().json()
        self.assertEqual([x["paid"] for x in result["audit"]], [101, 133, 267])
        self.assertEqual([x["unit"] for x in result["audit"]], [51, None, None])
        self.assertEqual(result["lots"]["oats"][0]["cents"], 50)
        self.assertEqual(
            sum(result["due"])
            + sum(lot["cents"] for lots in result["lots"].values() for lot in lots),
            501,
        )
        bill["paid_lines"] = {"oats": 0, "rice": 500, "apple": 1}
        self.assertEqual(settle().json()["audit"][0]["paid"], 0)
        for entries in [
            {"oats": 502},
            {"oats": 1, "rice": 2, "apple": 3},
            {"banana": 10},
            {"rice": -1},
            {"rice": 1.5},
        ]:
            bill["paid_lines"] = entries
            self.assertEqual(settle().status_code, 422)

    def test_credit_carries(self):
        first = {
            "receipt": 101,
            "payer": 0,
            "lines": [{"name": "oats", "grams": [0, 250], "packs": 1, "cents": 130}],
        }
        r = self.client.post("/flat/settle", json=first).json()
        self.assertEqual(r["due"], [0, 51])
        self.assertEqual(r["lots"]["oats"][0]["cents"], 50)
        second = {
            "receipt": 0,
            "payer": 1,
            "lines": [{"name": "oats", "grams": [0, 250], "packs": 0, "cents": 0}],
            "lots": r["lots"],
        }
        s = self.client.post("/flat/settle", json=second).json()
        self.assertEqual(s["transfers"], [{"sender": 1, "to": 0, "cents": 50}])
        self.assertFalse(s["lots"]["oats"])
        for mode in ["Equal", "Half each"]:
            data = self.client.post("/flat/settle", json={**first, "mode": mode}).json()
            self.assertEqual(sum(data["due"]), sum(data["credit"]))
        self.assertEqual(
            self.client.post(
                "/flat/settle", json={**first, "adjustments": [0, 1]}
            ).status_code,
            422,
        )

    def test_minimum_transfers(self):
        from flat.service import transfers

        self.assertEqual(len(transfers([-3, -5, -4, 4, 3, 5])), 3)

    def test_concurrent_save(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, {"FLAT_DB": d + "/db"}),
        ):
            token = self.client.post("/flat/create", json={"name": "Test"}).json()[
                "code"
            ]
            h = {"Authorization": "Bearer " + token}
            self.assertEqual(
                self.client.get(
                    "/flat/state", headers={"Authorization": "Bearer invalid"}
                ).status_code,
                404,
            )
            data = self.client.get("/flat/state", headers=h).json()
            self.assertEqual(
                self.client.put("/flat/state", json=data, headers=h).status_code, 200
            )
            self.assertEqual(
                self.client.put("/flat/state", json=data, headers=h).status_code, 409
            )
