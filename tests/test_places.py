"""Checks for place-tag resolution, the committed place file and the galaxy layout."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from basket import places  # noqa: E402
from basket.neighbourhood import family_neighbour_rate, galaxy  # noqa: E402
from basket.showcase import DemoCatalog  # noqa: E402


class TagChecks(unittest.TestCase):
    def test_only_an_english_country_tag_resolves(self):
        self.assertEqual(places.country_of('en:france'), 'france')
        self.assertEqual(places.country_of('en:united-states'), 'united-states')
        for tag in ('en:world', 'en:europe', 'en:brittany', 'fr:Lait : France',
                    'es:Girona', 'france', '', None, 42):
            with self.subTest(tag=tag):
                self.assertIsNone(places.country_of(tag))

    def test_every_country_has_a_name_and_a_position_on_earth(self):
        for key, (name, latitude, longitude) in places.COUNTRIES.items():
            with self.subTest(country=key):
                self.assertTrue(name)
                self.assertTrue(-90 <= latitude <= 90)
                self.assertTrue(-180 <= longitude <= 180)

    def test_the_projection_fills_the_box_and_puts_north_up(self):
        width, height = 640, 320
        for latitude, longitude, wanted in ((90, -180, (0.0, 0.0)), (-90, 180, (640.0, 320.0)),
                                            (0, 0, (320.0, 160.0))):
            self.assertEqual(places.project(latitude, longitude, width, height), wanted)
        north = places.project(60, 0, width, height)[1]
        south = places.project(10, 0, width, height)[1]
        self.assertLess(north, south)


class PlaceFileChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.places = places.load()
        cls.catalog = DemoCatalog()
        cls.codes = [row['code'] for row in cls.catalog.rows.values()]

    def test_the_committed_file_matches_a_rebuild(self):
        finished = subprocess.run([sys.executable, 'scripts/build_places.py', '--verify'],
                                  cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(finished.returncode, 0, finished.stderr)

    def test_the_file_states_its_source_revision(self):
        payload = json.loads((ROOT / 'data/product_places.json').read_text())
        manifest = json.loads((ROOT / 'data/catalog_manifest.json').read_text())
        self.assertEqual(payload['revision'], manifest['revision'])
        self.assertEqual(payload['version'], 'places-v1')

    def test_france_leads_where_the_displayed_products_are_sold(self):
        by_country, unresolved, listed = places.counts(self.places, self.codes)
        self.assertEqual(max(by_country, key=by_country.get), 'france')
        self.assertLessEqual(listed, len(self.codes))
        self.assertLessEqual(unresolved, listed)
        self.assertLessEqual(max(by_country.values()), listed)

    def test_origins_are_recorded_for_fewer_products_than_selling_countries(self):
        _, _, sold = places.counts(self.places, self.codes, 'countries')
        _, _, grown = places.counts(self.places, self.codes, 'origins')
        self.assertLess(grown, sold)

    def test_an_unknown_barcode_contributes_nothing(self):
        by_country, unresolved, listed = places.counts(self.places, ['not-a-barcode'])
        self.assertEqual((by_country, unresolved, listed), ({}, 0, 0))

    def test_markers_are_ordered_largest_first_and_sit_inside_the_box(self):
        by_country, _, _ = places.counts(self.places, self.codes)
        marks = places.points(by_country, 640, 320)
        self.assertEqual([mark['count'] for mark in marks],
                         sorted((mark['count'] for mark in marks), reverse=True))
        for mark in marks:
            self.assertTrue(0 <= mark['x'] <= 640 and 0 <= mark['y'] <= 320)
            self.assertEqual(mark['name'], places.COUNTRIES[mark['country']][0])


class GalaxyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = DemoCatalog()
        cls.points = galaxy(cls.catalog)

    def test_every_displayed_product_is_placed_once_inside_the_box(self):
        self.assertEqual({point['group_id'] for point in self.points}, set(self.catalog.rows))
        for point in self.points:
            self.assertTrue(-1.0 <= point['x'] <= 1.0 and -1.0 <= point['y'] <= 1.0)
            self.assertEqual(point['family'], self.catalog.rows[point['group_id']]['family'])

    def test_the_same_catalog_gives_the_same_picture(self):
        self.assertEqual(self.points, galaxy(self.catalog))

    def test_the_three_families_sit_apart_on_the_plane(self):
        middles = {}
        for family in {point['family'] for point in self.points}:
            chosen = [point for point in self.points if point['family'] == family]
            middles[family] = (sum(p['x'] for p in chosen) / len(chosen),
                               sum(p['y'] for p in chosen) / len(chosen))
        keys = sorted(middles)
        for index, left in enumerate(keys):
            for right in keys[index + 1:]:
                gap = max(abs(a - b) for a, b in zip(middles[left], middles[right]))
                self.assertGreater(gap, 0.1, f'{left} and {right} overlap on the plane')

    def test_most_nearest_neighbours_share_a_family(self):
        rate = family_neighbour_rate(self.catalog)
        self.assertTrue(0.0 <= rate <= 1.0)
        self.assertGreater(rate, 0.9)


if __name__ == '__main__':
    unittest.main()
