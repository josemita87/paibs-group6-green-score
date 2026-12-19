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


class ProvenanceTests(unittest.TestCase):
    """A number from a model draft must not read as a human result."""

    def test_a_named_person_counts_as_an_independent_human_review(self):
        from scripts.evaluate_showcase import independent_human_review, reviewers
        rows = [dict(review_id='a', reviewer='Joan Batllo'), dict(review_id='b', reviewer='Joan Batllo')]
        self.assertEqual(reviewers(rows), ['Joan Batllo'])
        self.assertTrue(independent_human_review(reviewers(rows)))

    def test_a_draft_marker_anywhere_makes_the_sheet_not_human(self):
        from scripts.evaluate_showcase import independent_human_review
        for name in ('Codex (AI draft)', 'claude', 'GPT-5 pass', 'model draft', 'Joan, AI-assisted'):
            with self.subTest(name=name):
                self.assertFalse(independent_human_review([name]))
        self.assertFalse(independent_human_review(['Joan Batllo', 'Codex (AI draft)']))

    def test_a_name_that_merely_contains_a_mark_is_still_a_human(self):
        from scripts.evaluate_showcase import independent_human_review
        for name in ('Raissa', 'Zaid', 'Claire', 'Mikail', 'Aisha Rahman', 'Modelina'):
            with self.subTest(name=name):
                self.assertTrue(independent_human_review([name]))

    def test_a_malformed_sheet_is_reported_as_a_value_error(self):
        from scripts.evaluate_showcase import score, validate
        blind = dict(review_id='a', original='oats', label='', reason='')
        with self.assertRaises(ValueError):
            validate([{'review_id': 'a'}], [blind])
        prediction = dict(method='rules', original='1', candidate='2', review_id='zz',
                          score_before='10', score_after='11',
                          protein_before='3', protein_after='3')
        with self.assertRaises(ValueError):
            score([prediction], {'a': 'acceptable'})

    def test_an_unrecorded_reviewer_is_not_an_independent_human_review(self):
        from scripts.evaluate_showcase import independent_human_review, reviewers
        self.assertEqual(reviewers([dict(review_id='a', reviewer=' ')]), [])
        self.assertFalse(independent_human_review([]))

    def test_the_published_draft_sheet_is_flagged_as_a_draft(self):
        import csv
        from pathlib import Path
        from scripts.evaluate_showcase import BENCH, independent_human_review, reviewers
        path = Path(BENCH) / 'Group6-Final-AI-Review.csv'
        with path.open(encoding='utf-8-sig', newline='') as file:
            rows = list(csv.DictReader(file))
        self.assertFalse(independent_human_review(reviewers(rows)),
                         'the published dry run must stay marked as a draft')


class KappaTests(unittest.TestCase):
    def matrix(self, counts):
        from scripts.evaluate_showcase import LABELS
        return {a: {b: counts.get((a, b), 0) for b in sorted(LABELS)} for a in sorted(LABELS)}

    def test_complete_agreement_gives_one(self):
        from scripts.compare_benchmark_reviews import cohen_kappa
        matrix = self.matrix({('acceptable', 'acceptable'): 8, ('ambiguous', 'ambiguous'): 2})
        self.assertAlmostEqual(cohen_kappa(matrix, 10), 1.0)

    def test_agreement_only_by_chance_gives_about_zero(self):
        from scripts.compare_benchmark_reviews import cohen_kappa
        matrix = self.matrix({('acceptable', 'acceptable'): 36, ('acceptable', 'ambiguous'): 24,
                              ('ambiguous', 'acceptable'): 24, ('ambiguous', 'ambiguous'): 16})
        self.assertAlmostEqual(cohen_kappa(matrix, 100), 0.0)

    def test_one_label_used_by_both_reviewers_is_reported_as_one(self):
        # Chance agreement is already complete here, so kappa is undefined.
        # The function returns 1.0 rather than dividing by zero. Read it with the
        # label counts beside it: 54 identical labels say nothing about judgement.
        from scripts.compare_benchmark_reviews import cohen_kappa
        matrix = self.matrix({('acceptable', 'acceptable'): 54})
        self.assertEqual(cohen_kappa(matrix, 54), 1.0)

    def test_no_pairs_gives_zero(self):
        from scripts.compare_benchmark_reviews import cohen_kappa
        self.assertEqual(cohen_kappa(self.matrix({}), 0), 0.0)
