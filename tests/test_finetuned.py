import json
import unittest

from scripts.train_encoder import REPORT, labelled_pairs, triplets


class FinetunedChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = labelled_pairs()
        cls.report = json.loads(REPORT.read_text())

    def test_triplets_never_cross_partitions(self):
        partition_of = {}
        for part, original, candidate, _, _ in self.pairs:
            for gid in (original, candidate):
                self.assertEqual(partition_of.setdefault(gid, part), part)

    def test_triplets_pair_acceptable_with_unacceptable_of_one_original(self):
        labels = {(o, c): label for _, o, c, _, label in self.pairs}
        for part in ('train', 'validation', 'test'):
            found = triplets(self.pairs, part)
            self.assertEqual(len(found), self.report['triplets'][part])
            for anchor, positive, negative in found:
                self.assertEqual(labels[(anchor, positive)], 'acceptable')
                self.assertEqual(labels[(anchor, negative)], 'unacceptable')

    def test_selection_used_validation_only(self):
        grid = self.report['validation_grid']
        best = max(grid, key=lambda g: (g['triplet_accuracy'], g['auc_acceptable_over_unacceptable'],
                                        -g['epochs'], -g['margin']))
        self.assertEqual((best['margin'], best['epochs']),
                         (self.report['selected']['margin'], self.report['selected']['epochs']))
        self.assertTrue(all('test' not in str(key) for row in grid for key in row))

    def test_breakfast_demo_can_rank_with_the_finetuned_encoder(self):
        from basket.showcase import DemoCatalog
        catalog = DemoCatalog('finetuned')
        self.assertEqual(catalog.encoder_name, 'finetuned')
        for gid in (2459, 365, 8649):
            original = catalog.rows[gid]
            for other in catalog.alternatives(gid):
                self.assertEqual(catalog.rows[other]['family'], original['family'])
                self.assertGreater(catalog.rows[other]['environmental_score'], original['environmental_score'])

    def test_report_states_label_provenance(self):
        self.assertIn('model-drafted', self.report['label_source'])
        self.assertIn('not with people', self.report['warning'])


if __name__ == '__main__':
    unittest.main()
