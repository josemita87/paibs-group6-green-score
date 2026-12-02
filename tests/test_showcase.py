import unittest

from basket.showcase import DemoCatalog, best_option, compare, enumerate_options, nutrient_totals, reachable_bounds


class ShowcaseChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = DemoCatalog()
        cls.ids = (2459, 365, 8649)
        cls.q = (40, 200, 125)

    def test_budget_and_lock_change_the_selected_slot(self):
        for locks, slot in [([False] * 3, 1), ([False, True, False], 0)]:
            selected = compare(self.catalog, self.ids, self.q, locks, 1)
            self.assertEqual([i for i in range(3) if selected[i] != self.ids[i]], [slot])
            row = self.catalog.rows[selected[slot]]
            original = self.catalog.rows[self.ids[slot]]
            self.assertGreater(row['environmental_score'], original['environmental_score'])
            self.assertEqual(row['comparison_unit'], original['comparison_unit'])

    def test_no_changes_and_infeasible_bounds(self):
        self.assertEqual(compare(self.catalog, self.ids, self.q, [False]*3, 0), self.ids)
        self.assertEqual(compare(self.catalog, self.ids, self.q, [True]*3, 3), self.ids)
        for limits in [dict(protein_floor=999), dict(sugar_cap=0), dict(salt_cap=0)]:
            self.assertIsNone(compare(self.catalog, self.ids, self.q, [False]*3, 3, **limits))

    def test_original_protein_floor_redirects_the_locked_swap(self):
        before = nutrient_totals([self.catalog.rows[i] for i in self.ids], self.q)['proteins']
        locks = [False, True, False]
        unconstrained = compare(self.catalog, self.ids, self.q, locks, 1)
        kept = compare(self.catalog, self.ids, self.q, locks, 1, protein_floor=before)
        protein = lambda sel: nutrient_totals([self.catalog.rows[i] for i in sel], self.q)['proteins']
        self.assertLess(protein(unconstrained), before)
        self.assertGreaterEqual(protein(kept), before - 1e-9)
        self.assertEqual(kept[1], self.ids[1])
        self.assertNotEqual(kept, self.ids)

    def test_totals_scale_with_portion(self):
        rows = [self.catalog.rows[i] for i in self.ids]
        totals = nutrient_totals(rows, self.q)
        for n, value in nutrient_totals(rows, [2*q for q in self.q]).items():
            self.assertAlmostEqual(value, 2 * totals[n])

    def test_conflicting_limits_have_no_single_bound_fix(self):
        options = enumerate_options(self.catalog, self.ids, self.q, [False] * 3)
        self.assertEqual(reachable_bounds(options, 2, (0, 999, None)), {})

    def test_swap_budgets_respect_locks_and_declines(self):
        locks = [False, True, False]
        declined = (self.ids[0], compare(self.catalog, self.ids, self.q, locks, 1)[0])
        options = enumerate_options(self.catalog, self.ids, self.q, locks, {declined})
        previous = float('-inf')
        for budget in range(4):
            best = best_option(options, budget, (None, None, None))
            self.assertLessEqual(best.changes, budget)
            self.assertEqual(best.ids[1], self.ids[1])
            self.assertNotEqual(best.ids[0], declined[1])
            self.assertGreaterEqual(best.score, previous)
            previous = best.score
