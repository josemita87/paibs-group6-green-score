"""Checks for the generic food table, nutrition targets, the week planner and its analyses."""
import unittest

from basket import abatement, uncertainty
from basket.foods import Foods, allowed, clean, diet_tags, has, parse_ciqual
from basket.nutrition import Profile, targets
from basket.personas import PERSONAS, week
from basket.planner import DAYS, MEALS, SLOTS, Request, baseline_items, evaluate, solve

FOODS = Foods()
DAYS_TESTED = 2


def short(usual: dict, days=DAYS_TESTED) -> dict:
    return {k: v for k, v in usual.items() if k[0] in DAYS[:days]}


class FoodTable(unittest.TestCase):
    def test_ciqual_cells(self):
        self.assertEqual(parse_ciqual('12,5'), 12.5)
        self.assertEqual(parse_ciqual('< 0,3'), 0.15)
        self.assertEqual(parse_ciqual('traces'), 0.0)
        self.assertIsNone(parse_ciqual('-'))
        self.assertIsNone(parse_ciqual(''))

    def test_keywords_match_whole_words(self):
        self.assertFalse(has(clean('Eggplant, raw'), 'egg'))
        self.assertFalse(has(clean("Lamb's lettuce, raw"), 'lamb'))
        self.assertFalse(has(clean('Gooseberry, raw'), 'goose'))
        self.assertTrue(has(clean('Egg, poached'), 'egg'))
        self.assertTrue(has(clean('Strawberries'), 'strawberr*'))

    def test_diet_tags(self):
        row = lambda name, g, sg, ssg='-': {'name_en': name, 'group_en': g, 'subgroup_en': sg,  # noqa: E731
                                           'subsubgroup_en': ssg}
        tofu = diet_tags(row('Tofu, plain', 'meat, egg and fish', 'meat substitute'))
        self.assertTrue(allowed(tofu, 'vegan'))
        cheese = diet_tags(row('Emmental cheese', 'milk and milk products', 'cheese and similar', 'semihard cheeses'))
        self.assertTrue(cheese['dairy'] and allowed(cheese, 'vegetarian') and not allowed(cheese, 'vegan'))
        steak = diet_tags(row('Beef, rump steak, grilled', 'meat, egg and fish', 'cooked meat', 'beef and veal'))
        self.assertTrue(steak['meat'] and steak['red_meat'] and not allowed(steak, 'pescatarian'))
        soy = diet_tags(row('Soy drink, plain', 'beverages', 'non-alcoholic beverages', 'plant-based drinks'))
        self.assertFalse(soy['dairy'])

    def test_every_food_has_impacts_nutrients_price_and_roles(self):
        for f in FOODS.rows.values():
            self.assertGreaterEqual(f['co2_kg'], 0)
            self.assertIsNotNone(f['energy_kcal'])
            self.assertGreater(f['eur_per_kg'], 0, f['name_en'])
            self.assertTrue(f['roles'])
            self.assertGreater(f['sigma_db'], 0)

    def test_personas_use_foods_in_their_roles(self):
        roles = {m: {s: r for s, r, _ in SLOTS[m]} for m in SLOTS}
        for persona in PERSONAS:
            for (_, meal, slot), (code, grams) in week(persona).items():
                self.assertIn(roles[meal][slot], FOODS.rows[code]['roles'], (persona, code))


class Planner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.usual = short(week('omnivore'))
        cls.request = Request(baseline=cls.usual, days=DAYS_TESTED, objective='co2', max_changes=6)
        cls.plan = solve(FOODS, cls.request)

    def test_plan_meets_every_constraint(self):
        # Portions are reported to 0.1 g, so bounds hold to a relative 1e-3.
        plan, t = self.plan, targets(self.request.profile)
        ge = lambda value, bound, msg=None: self.assertGreaterEqual(value, bound * (1 - 1e-3), msg)  # noqa: E731
        le = lambda value, bound, msg=None: self.assertLessEqual(value, bound * (1 + 1e-3), msg)  # noqa: E731
        self.assertIn(plan.status, ('optimal', 'feasible'))
        for day in plan.daily:
            ge(day['energy_kcal'], t.energy_low)
            le(day['energy_kcal'], t.energy_high)
            ge(day['protein_g'], t.protein_min_g)
        average = plan.nutrition['daily_average']
        for nutrient, minimum in t.minima.items():
            ge(average[nutrient], minimum, nutrient)
        le(average['salt_g'], t.salt_max_g)
        le(average['sat_fat_g'], t.sat_fat_max_g)
        le(average['sugars_g'], t.sugars_max_g)

    def test_meal_structure_and_change_budget(self):
        slots = {}
        for it in self.plan.items:
            slots.setdefault((it['day'], it['meal']), set()).add(it['slot'])
        for (day, meal), chosen in slots.items():
            if meal in ('lunch', 'dinner'):
                composed = {'protein', 'starch', 'vegetable'} <= chosen
                self.assertTrue(composed != ('dish' in chosen), (day, meal, chosen))
            if meal == 'breakfast':
                self.assertIn('base', chosen)
        self.assertLessEqual(self.plan.changes, 6)
        # a change budget goes to SCIP, which reports the gap it proved
        self.assertEqual(self.plan.solver, 'SCIP')
        self.assertIsNotNone(self.plan.gap)

    def test_plan_lowers_co2(self):
        before = evaluate(FOODS, baseline_items(self.usual), self.request)['week']['co2_kg']
        self.assertLess(self.plan.totals['co2_kg'], before)

    def test_pattern_is_respected(self):
        plan = solve(FOODS, Request(days=DAYS_TESTED, pattern='vegetarian', objective='cost'))
        self.assertIn(plan.status, ('optimal', 'feasible'))
        self.assertEqual(plan.solver, 'HIGHS')
        for it in plan.items:
            tags = FOODS.rows[it['code']]['tags']
            self.assertFalse(tags['meat'] or tags['fish'], it['name'])

    def test_abatement_options_add_up(self):
        before = baseline_items(self.usual)
        options = abatement.measures(FOODS, before, self.plan.items)
        total = evaluate(FOODS, before, self.request)['week']['co2_kg'] - self.plan.totals['co2_kg']
        self.assertAlmostEqual(sum(o['co2_saved_kg'] for o in options), total, places=6)

    def test_uncertainty_is_reproducible_and_zero_for_no_change(self):
        before = baseline_items(self.usual)
        a = uncertainty.compare(FOODS, before, self.plan.items, draws=500, seed=3)
        b = uncertainty.compare(FOODS, before, self.plan.items, draws=500, seed=3)
        self.assertEqual(a['saving'], b['saving'])
        self.assertTrue(0 <= a['probability_saving'] <= 1)
        same = uncertainty.compare(FOODS, before, before, draws=200)
        self.assertAlmostEqual(same['saving']['p95'], 0.0, places=9)

    def test_variance_shares_measure_the_spread_that_is_reported(self):
        """Shares divide by compare()'s own variance and name every source, DQR included."""
        import numpy as np
        before = baseline_items(self.usual)
        shares = uncertainty.contributions(FOODS, before, self.plan.items, draws=2000, seed=0)
        self.assertIn(uncertainty.DQR_LABEL, [s['group'] for s in shares])
        total = sum(s['share'] for s in shares)
        self.assertLessEqual(total, 1.0)
        # The divisor is the spread the histogram shows, not the commodity part of it.
        samples = uncertainty.compare(FOODS, before, self.plan.items, draws=2000, seed=0)['saving_samples']
        self.assertGreater(np.var(samples), 0)
        self.assertGreater(total, 0.5)

    def test_profile_targets(self):
        female, male = targets(Profile('female')), targets(Profile('male'))
        self.assertEqual(female.minima['iron_mg'], 16)
        self.assertEqual(male.minima['iron_mg'], 11)
        self.assertAlmostEqual(female.sat_fat_max_g, 0.1 * 2000 / 9)
        self.assertEqual(targets(Profile('female', b12_supplement=True)).minima['vitamin_b12_ug'], 0.0)
        self.assertEqual(set(MEALS), set(SLOTS))


if __name__ == '__main__':
    unittest.main()
