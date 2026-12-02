"""Checks for the display layout of one family around a chosen product."""
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / 'app'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from basket.neighbourhood import better_than, disc, score_band  # noqa: E402
from basket.showcase import DemoCatalog  # noqa: E402

CENTRE = 2459


class DiscChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = DemoCatalog()
        cls.points = disc(cls.catalog, CENTRE)

    def test_the_family_is_complete_and_the_chosen_product_is_the_centre(self):
        family = self.catalog.rows[CENTRE]['family']
        members = {gid for gid, row in self.catalog.rows.items() if row['family'] == family}
        self.assertEqual({point['group_id'] for point in self.points}, members)
        centre = self.points[-1]
        self.assertEqual(centre['group_id'], CENTRE)
        self.assertEqual((centre['radius'], centre['cosine'], centre['x'], centre['y']), (0.0, 1.0, 0.0, -0.0))

    def test_the_radius_is_the_cosine_distance_and_fills_the_disc(self):
        for point in self.points:
            self.assertAlmostEqual(math.hypot(point['x'], point['y']), point['radius'])
            self.assertLessEqual(point['radius'], 1.0)
            self.assertAlmostEqual(point['cosine'], self.catalog.encoder.cosine(CENTRE, point['group_id']))
        self.assertAlmostEqual(max(point['radius'] for point in self.points), 1.0)

    def test_a_nearer_product_is_drawn_later_and_sits_closer_in(self):
        radii = [point['radius'] for point in self.points]
        self.assertEqual(radii, sorted(radii, reverse=True))
        shortlist = self.catalog.alternatives(CENTRE)
        nearest = {point['group_id'] for point in self.points[-1 - len(shortlist) * 4:]}
        self.assertTrue(set(shortlist) <= nearest, 'the shortlist should land near the centre')

    def test_the_same_catalog_gives_the_same_picture(self):
        self.assertEqual(self.points, disc(self.catalog, CENTRE))

    def test_a_limit_keeps_the_nearest_products_and_the_centre(self):
        few = disc(self.catalog, CENTRE, limit=6)
        self.assertEqual(len(few), 6)
        self.assertEqual(few, self.points[-6:])

    def test_a_product_outside_the_displayed_catalog_is_refused(self):
        with self.assertRaises(KeyError):
            disc(self.catalog, -1)


class ScoreChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = DemoCatalog()

    def test_better_than_counts_only_lower_scores(self):
        scores = [row['environmental_score'] for row in self.catalog.rows.values()]
        self.assertEqual(better_than(self.catalog, None, min(scores)), 0.0)
        self.assertLess(better_than(self.catalog, None, max(scores)), 1.0)
        middle = sorted(scores)[len(scores) // 2]
        self.assertAlmostEqual(better_than(self.catalog, None, middle),
                               sum(value < middle for value in scores) / len(scores))

    def test_a_family_is_ranked_against_its_own_products_only(self):
        family = self.catalog.rows[CENTRE]['family']
        scores = [row['environmental_score'] for row in self.catalog.rows.values()
                  if row['family'] == family]
        self.assertAlmostEqual(better_than(self.catalog, family, 70),
                               sum(value < 70 for value in scores) / len(scores))

    def test_the_band_covers_every_product_between_its_ends(self):
        low, high, counts = score_band(self.catalog, None, 20)
        scores = [row['environmental_score'] for row in self.catalog.rows.values()]
        self.assertEqual((low, high), (float(min(scores)), float(max(scores))))
        self.assertEqual(sum(counts), len(scores))
        self.assertEqual(len(counts), 20)

    def test_an_unknown_family_has_no_products(self):
        self.assertEqual(better_than(self.catalog, 'biscuits', 50), 0.0)
        self.assertEqual(score_band(self.catalog, 'biscuits', 4), (0.0, 0.0, [0, 0, 0, 0]))


class MapMarkupChecks(unittest.TestCase):
    """The map is served as an image, so its document must stand on its own."""

    @classmethod
    def setUpClass(cls):
        import ui
        from basket.storefront import grade_label
        cls.ui = ui
        cls.catalog = DemoCatalog()
        cls.rows = {gid: {**row, 'grade': grade_label(row['environmental_grade'])}
                    for gid, row in cls.catalog.rows.items()}
        cls.points = disc(cls.catalog, CENTRE)
        cls.shortlist = cls.catalog.alternatives(CENTRE)

    def marks(self, svg):
        return [(float(x), float(y)) for x, y in
                re.findall(r'<g class="pick"[^>]*><circle cx="([\d.]+)" cy="([\d.]+)"', svg)]

    def test_the_document_carries_its_namespace_size_and_style(self):
        svg = self.ui.neighbourhood_svg(self.points, self.rows, CENTRE, self.shortlist)
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg)
        self.assertIn('<style>', svg)
        self.assertRegex(svg, r'width="\d+" height="\d+"')

    def test_every_product_is_drawn_once(self):
        svg = self.ui.neighbourhood_svg(self.points, self.rows, CENTRE, self.shortlist)
        plain = svg.count('<circle class="dot"')
        self.assertEqual(plain + len(self.shortlist) + 1, len(self.points))

    def test_shortlisted_marks_are_numbered_and_never_overlap(self):
        svg = self.ui.neighbourhood_svg(self.points, self.rows, CENTRE, self.shortlist)
        marks = self.marks(svg)
        self.assertEqual(len(marks), len(self.shortlist))
        for order in range(1, len(self.shortlist) + 1):
            self.assertIn(f'text-anchor="middle">{order}</text>', svg)
        for index, (x, y) in enumerate(marks):
            for other_x, other_y in marks[index + 1:]:
                self.assertGreaterEqual(math.hypot(x - other_x, y - other_y), 22.0)

    def test_separating_two_marks_keeps_each_distance_from_the_centre(self):
        svg = self.ui.neighbourhood_svg(self.points, self.rows, CENTRE, self.shortlist)
        middle = 290 / 2
        located = {point['group_id']: point for point in self.points}
        wanted = sorted(round(math.hypot(located[gid]['x'], located[gid]['y']) * (290 / 2 - 16), 1)
                        for gid in self.shortlist)
        drawn = sorted(round(math.hypot(x - middle, y - middle), 1) for x, y in self.marks(svg))
        for left, right in zip(wanted, drawn):
            self.assertAlmostEqual(left, right, places=0)

    def test_a_card_lists_each_shortlisted_product_with_its_cosine(self):
        card = self.ui.neighbourhood_card('Breakfast cereal', self.points, self.rows, CENTRE,
                                          self.shortlist)
        self.assertIn('data:image/svg+xml;utf8,', card)
        self.assertEqual(card.count('<li>'), len(self.shortlist))
        for gid in self.shortlist:
            self.assertIn(f'cosine {self.catalog.encoder.cosine(CENTRE, gid):.2f}', card)

    def test_a_card_with_nothing_shortlisted_gives_the_reason(self):
        card = self.ui.neighbourhood_card('Plant drink', self.points, self.rows, CENTRE, (),
                                          'Kept: this slot is locked')
        self.assertIn('Kept: this slot is locked', card)
        self.assertNotIn('<li>', card)

    def test_a_product_name_cannot_inject_markup(self):
        rows = dict(self.rows)
        gid = self.shortlist[0]
        rows[gid] = {**rows[gid], 'name': '<script>alert(1)</script>'}
        card = self.ui.neighbourhood_card('Breakfast cereal', self.points, rows, gid, [gid])
        self.assertNotIn('<script>', card)


class BannerChecks(unittest.TestCase):
    BAND = (20.0, 100.0, [1, 2, 3, 4])

    def banner(self, **changes):
        import ui
        defaults = dict(points_gained=9.3, changed=1, band=self.BAND, before=71.0, after=80.3,
                        before_rank=0.26, after_rank=0.48)
        return ui.impact_banner(**{**defaults, **changes})

    def test_a_gain_names_the_points_and_both_ranks(self):
        markup = self.banner()
        self.assertIn('+9.3', markup)
        self.assertIn('after 1 swap.', markup)
        self.assertIn('above 48%', markup)
        self.assertIn('up from 26%', markup)

    def test_several_swaps_read_as_plural(self):
        self.assertIn('after 3 swaps.', self.banner(changed=3))

    def test_no_gain_is_stated_rather_than_shown_as_zero(self):
        markup = self.banner(points_gained=0.0, changed=0, after=71.0, after_rank=0.26)
        self.assertNotIn('+0.0', markup)
        self.assertIn('Already the best basket we can reach', markup)

    def test_a_search_that_never_ran_is_not_reported_as_a_result(self):
        markup = self.banner(points_gained=0.0, changed=0, considered=False)
        self.assertIn('No swap was allowed', markup)
        self.assertNotIn('Already the best', markup)

    def test_the_markers_stay_inside_the_track(self):
        for before, after in ((0.0, 500.0), (500.0, 0.0), (20.0, 100.0)):
            markup = self.banner(before=before, after=after)
            for value in re.findall(r'left:([\d.]+)%', markup):
                self.assertLessEqual(float(value), 100.0)
                self.assertGreaterEqual(float(value), 0.0)

    def test_an_empty_family_does_not_divide_by_zero(self):
        self.assertIn('class="band"', self.banner(band=(0.0, 0.0, [0, 0])))


if __name__ == '__main__':
    unittest.main()
