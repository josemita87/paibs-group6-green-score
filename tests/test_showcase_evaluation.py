import unittest

from scripts.evaluate_showcase import score, validate


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.blind = dict(review_id='a', original='oats', label='', reason='')
        self.review = dict(self.blind, label='acceptable', reason='Served cold.')
        self.prediction = dict(method='rules', original='1', candidate='2', review_id='a',
                               score_before='10', score_after='11', protein_before='3', protein_after='3')

    def test_review_integrity(self):
        self.assertEqual(validate([self.review], [self.blind]), {'a': 'acceptable'})
        for bad in ([], [self.review]*2, [dict(self.review, original='rice')],
                    [dict(self.review, label='maybe')], [dict(self.review, reason=' ')]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(bad, [self.blind])

    def test_each_gate_and_abstention(self):
        for label, edits, successes, abstentions in (
                ('acceptable', {}, 1, 0), ('ambiguous', {}, 0, 0),
                ('unacceptable', {}, 0, 0), ('acceptable', {'score_after': '10'}, 0, 0),
                ('acceptable', {'protein_after': '2'}, 0, 0), ('acceptable', {'candidate': ''}, 0, 1)):
            with self.subTest(label=label, edits=edits):
                counts = score([dict(self.prediction, **edits)], {'a': label})['rules']
                self.assertEqual(counts, dict(requests=1, successes=successes, abstentions=abstentions))

    def test_shared_pair_and_duplicate_request(self):
        second = dict(self.prediction, method='encoder')
        results = score([self.prediction, second], {'a': 'acceptable'})
        self.assertEqual(results['rules'], results['encoder'])
        with self.assertRaises(ValueError):
            score([self.prediction]*2, {'a': 'acceptable'})

    def test_review_agreement_matches_by_id(self):
        from scripts.compare_benchmark_reviews import agreement
        second = dict(self.review, review_id='b')
        report = agreement([self.review, second], [second, dict(self.review, label='ambiguous')],
                           [self.blind, dict(self.blind, review_id='b')])
        self.assertEqual((report['agree'], report['pairs']), (1, 2))
        self.assertEqual(report['first_by_second']['acceptable']['ambiguous'], 1)
        self.assertEqual(report['disagreements'][0]['review_id'], 'a')
