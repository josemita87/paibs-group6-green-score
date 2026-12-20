"""Regression checks for the household extension, using the real food table."""

import os
import tempfile
import unittest
from unittest.mock import patch

from flat.catalog import catalog
from flat.engine import Member, Week, plan, preference

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


def breakfast(**kwargs):
    return Member(name="A", away=set(range(1, 21)), **kwargs)


class HouseholdTests(unittest.TestCase):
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

    def test_fixed_pack_comparison(self):
        members = [Member(name=x, away=set(range(3, 21))) for x in "AB"]
        result = plan(
            Week(members=members, locks={0: "sunrise", 1: "pulse", 2: "chilli"})
        )
        self.assertEqual((result["total"], result["separate"]), (2559, 4248))
        self.assertAlmostEqual(sum(line["co2"] for line in result["lines"]), 3.064326)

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

    def test_routes(self):
        self.assertEqual(self.client.get("/flat/").status_code, 200)
        self.assertEqual(self.client.get("/flat/assets/app.js").status_code, 200)
        self.assertEqual(
            self.client.post(
                "/flat/plan", json={"members": [{"name": "a"}, {"name": "A"}]}
            ).status_code,
            422,
        )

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
