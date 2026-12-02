import unittest

from scripts.evaluate_showcase import validate


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.blind = dict(review_id='a', original='oats', label='', reason='')
        self.review = dict(self.blind, label='acceptable', reason='Served cold.')

    def test_review_integrity(self):
        self.assertEqual(validate([self.review], [self.blind]), {'a': 'acceptable'})
        for bad in ([], [self.review]*2, [dict(self.review, original='rice')],
                    [dict(self.review, label='maybe')], [dict(self.review, reason=' ')]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(bad, [self.blind])
