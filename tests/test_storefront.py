import unittest

from basket.images import choose_image, image_url, placeholder_url, product_folder
from basket.storefront import default_portion, fold, products, search


class ImageReferenceChecks(unittest.TestCase):
    def test_folder_follows_off_layout(self):
        self.assertEqual(product_folder('3017620422003'), '301/762/042/2003')
        self.assertEqual(product_folder('83737157124'), '008/373/715/7124')
        self.assertEqual(product_folder('20979485'), '20979485')

    def test_front_in_product_language_wins_then_raw_upload(self):
        sizes = {'100': {'h': 1, 'w': 1}, '200': None, '400': {'h': 1, 'w': 1}, 'full': None}
        images = [{'key': '2', 'rev': None, 'sizes': sizes}, {'key': '1', 'rev': None, 'sizes': sizes},
                  {'key': 'front_en', 'rev': 3, 'sizes': sizes}, {'key': 'front_fr', 'rev': 7, 'sizes': sizes}]
        self.assertEqual(choose_image(images, 'fr'), 'front_fr.7.400')
        self.assertEqual(choose_image(images, 'de'), 'front_en.3.400')
        self.assertEqual(choose_image(images[:2], 'fr'), '1.400')
        self.assertIsNone(choose_image([], 'fr'))
        self.assertEqual(image_url('20979485', 'front_fr.46.400'),
                         'https://images.openfoodfacts.org/images/products/20979485/front_fr.46.400.jpg')

    def test_every_product_gets_a_picture(self):
        self.assertTrue(placeholder_url('yogurts', 'Greek yogurt').startswith('data:image/svg+xml'))


class SearchChecks(unittest.TestCase):
    def test_prefix_matches_rank_first_and_ignore_accents(self):
        results = search('yo', limit=20)
        self.assertTrue(results)
        self.assertTrue(all(fold(r['name']).startswith('yo') for r in results[:5]))
        self.assertEqual(search('YAOURT', limit=5), search('yaourt', limit=5))

    def test_family_filter_and_barcode(self):
        self.assertTrue(all(r['family'] == 'yogurts' for r in search('nature', family='yogurts', limit=30)))
        code = next(iter(products()))
        self.assertIn(code, [r['code'] for r in search(code, limit=5)])

    def test_default_portion_uses_pack_size(self):
        self.assertEqual(default_portion({'product_quantity': 500.0, 'comparison_unit': 'g'}), (500.0, 'g'))
        self.assertEqual(default_portion({'product_quantity': None, 'comparison_unit': None}), (100.0, 'g'))


if __name__ == '__main__':
    unittest.main()
