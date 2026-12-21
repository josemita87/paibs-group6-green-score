import json
import unittest

from basket.general import AISLES, CATALOG, ROOT, GeneralCatalog, aisle_of
from basket.optimizer import Item, Limits, basket_totals, cost_eur, optimize
from basket.receipt import receipt


class AisleChecks(unittest.TestCase):
    def test_specific_use_wins_over_broad_category(self):
        self.assertEqual(aisle_of(['en:dairies', 'en:dairy-desserts', 'en:yogurts', 'en:yogurt-drinks']),
                         'yogurt_drinks')
        self.assertEqual(aisle_of(['en:dairies', 'en:dairy-desserts', 'en:yogurts']), 'yogurts')
        self.assertEqual(aisle_of(['en:beverages', 'en:plant-based-milk-alternatives']), 'plant_drinks')
        self.assertIsNone(aisle_of(['en:dietary-supplements']))
        self.assertIsNone(aisle_of(None))

    def test_aisle_ids_are_unique(self):
        ids = [aisle for aisle, *_ in AISLES]
        self.assertEqual(len(ids), len(set(ids)))


class GeneralCatalogChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = GeneralCatalog()
        cls.report = json.loads((ROOT / 'data/general_catalog_report.json').read_text())
        partitions = json.loads((ROOT / 'data/partitions.json').read_text())
        cls.held_out = {gid for unit in partitions['units'] if unit['partition'] != 'train'
                        for gid in unit['group_ids']}

    def test_catalog_goes_beyond_breakfast(self):
        rows = self.catalog.rows.values()
        self.assertEqual(len(self.catalog.rows), self.report['rows'])
        self.assertGreater(sum(r['family'] is None for r in rows), 1000)
        self.assertGreaterEqual(len({r['aisle'] for r in rows}), 20)

    def test_held_out_groups_never_enter(self):
        self.assertFalse(self.held_out & set(self.catalog.rows))

    def test_every_row_has_impact_and_nutrients(self):
        for row in self.catalog.rows.values():
            self.assertGreater(row['co2_kg_per_kg'], 0)
            self.assertIn(row['comparison_unit'], ('g', 'ml'))
            for nutrient in ('proteins', 'sugars', 'salt'):
                self.assertIsNotNone(row[f'{nutrient}_g_per_100'])

    def test_co2_agrees_with_ademe_for_the_same_agribalyse_version(self):
        agreement = self.report['co2_agreement_off_vs_ademe']['3.2']
        self.assertGreater(agreement['within_tolerance'] / agreement['compared'], 0.8)

    def test_alternatives_stay_in_aisle_and_unit_and_improve(self):
        for gid in sorted(self.catalog.rows)[:150]:
            row = self.catalog.rows[gid]
            for objective, better in (('score', lambda r: r['environmental_score'] > row['environmental_score']),
                                      ('climate', lambda r: r['co2_kg_per_kg'] < row['co2_kg_per_kg'])):
                for other in self.catalog.alternatives(gid, objective):
                    alt = self.catalog.rows[other]
                    self.assertEqual((alt['aisle'], alt['comparison_unit']),
                                     (row['aisle'], row['comparison_unit']))
                    self.assertTrue(better(alt))

    def test_every_barcode_of_a_group_resolves(self):
        for gid, row in list(self.catalog.rows.items())[:200]:
            for code in row['codes']:
                self.assertEqual(self.catalog.group_of(code), gid)


class OptimizerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = GeneralCatalog()
        pick = lambda q, a: cls.catalog.search(q, aisle=a, limit=1)[0]['group_id']  # noqa: E731
        cls.items = [Item(pick('Jambon', 'prepared_meats'), 200), Item(pick('Emmental', 'cheeses'), 150),
                     Item(pick('chips', 'salty_snacks'), 125), Item(pick('soja', 'plant_drinks'), 1000),
                     Item(pick('lentilles', 'legumes'), 500)]

    def test_climate_objective_never_increases_co2(self):
        result = optimize(self.catalog, self.items, Limits(max_changes=5), 'climate')
        before = basket_totals(self.catalog, [i.group_id for i in self.items], self.items)['co2_kg']
        after = basket_totals(self.catalog, result.ids, self.items)['co2_kg']
        self.assertEqual(result.status, 'optimal')
        self.assertLess(after, before)

    def test_score_objective_maximizes_score_sum_against_greedy(self):
        result = optimize(self.catalog, self.items, Limits(max_changes=5), 'score')
        best = sum(max(self.catalog.rows[g]['environmental_score'] for g in opts) for opts in result.options)
        self.assertEqual(basket_totals(self.catalog, result.ids, self.items)['score_sum'], best)

    def test_max_changes_and_locks_are_respected(self):
        locked = [Item(i.group_id, i.quantity, locked=True) if n == 0 else i for n, i in enumerate(self.items)]
        for budget in (0, 1, 2):
            result = optimize(self.catalog, locked, Limits(max_changes=budget), 'climate')
            self.assertLessEqual(result.changes, budget)
            self.assertEqual(result.ids[0], locked[0].group_id)

    def test_nutrient_floor_and_impossible_limits(self):
        protein = basket_totals(self.catalog, [i.group_id for i in self.items], self.items)['proteins']
        result = optimize(self.catalog, self.items, Limits(max_changes=5, min_proteins_g=protein), 'climate')
        self.assertGreaterEqual(basket_totals(self.catalog, result.ids, self.items)['proteins'], protein - 1e-3)
        impossible = optimize(self.catalog, self.items, Limits(min_proteins_g=10 * protein), 'climate')
        self.assertEqual(impossible.status, 'infeasible')

    def test_zero_extra_cost_holds_over_the_whole_basket(self):
        result = optimize(self.catalog, self.items, Limits(max_changes=5, max_extra_cost_eur=0), 'climate')
        delta = 0.0
        for item, gid in zip(self.items, result.ids):
            before = cost_eur(self.catalog.rows[item.group_id], item.quantity)
            after = cost_eur(self.catalog.rows[gid], item.quantity)
            if item.group_id == gid:
                continue
            # A changed position has both prices, so the limit covers every change.
            self.assertIsNotNone(before)
            self.assertIsNotNone(after)
            delta += after - before
        self.assertLessEqual(delta, 0.01)

    def test_rejected_swap_is_not_proposed_again(self):
        first = optimize(self.catalog, self.items, Limits(max_changes=5), 'climate')
        swaps = {(i.group_id, g) for i, g in zip(self.items, first.ids) if g != i.group_id}
        again = optimize(self.catalog, self.items, Limits(max_changes=5), 'climate', rejected=swaps)
        self.assertFalse(swaps & {(i.group_id, g) for i, g in zip(self.items, again.ids)})


class ReceiptChecks(unittest.TestCase):
    def test_receipt_totals_match_lines_and_stages(self):
        catalog = GeneralCatalog()
        items = [Item(gid, 250) for gid in sorted(catalog.rows)[:4]]
        result = optimize(catalog, items, Limits(max_changes=4), 'climate')
        rc = receipt(catalog, items, result.ids)
        for side in ('before', 'after'):
            self.assertAlmostEqual(rc['co2_kg'][side], sum(ln['co2_kg'][side] for ln in rc['lines']))
        self.assertAlmostEqual(rc['co2_kg']['saved_per_year_if_weekly'], 52 * rc['co2_kg']['saved'])
        self.assertEqual(rc['changes'], result.changes)
        self.assertTrue(CATALOG.exists())

    def test_a_missing_figure_makes_the_total_none_rather_than_zero(self):
        from basket.receipt import summed
        self.assertEqual(summed([1.0, 2.0]), 3.0)
        self.assertIsNone(summed([1.0, None]))

    def test_every_stage_total_reads_the_same_way_as_water_and_land(self):
        catalog = GeneralCatalog()
        items = [Item(gid, 250) for gid in sorted(catalog.rows)[:4]]
        rc = receipt(catalog, items, [it.group_id for it in items])
        for stage, sides in rc['co2_stages_kg'].items():
            for side, total in sides.items():
                lines = [ln['co2_stages_kg'][stage][side] for ln in rc['lines']]
                with self.subTest(stage=stage, side=side):
                    self.assertEqual(total, None if None in lines else sum(lines))


if __name__ == '__main__':
    unittest.main()
