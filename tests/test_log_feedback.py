"""Checks for the expo feedback recorder."""
import csv
from datetime import datetime
import io
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('log_feedback', ROOT / 'scripts/log_feedback.py')
log_feedback = importlib.util.module_from_spec(SPEC)
sys.modules['log_feedback'] = log_feedback
SPEC.loader.exec_module(log_feedback)

ANSWERS = {'task': 'Lock the drink and read the swap', 'observed_action': 'Locked it, read the cereal swap',
           'visitor_words': 'I would not eat that', 'accepted_swap_and_reason': 'No, wrong texture',
           'implication': 'Format matters more than score', 'change_to_test': 'Separate crunchy from flaked',
           'retest_result': ''}


class FeedbackFileChecks(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.path = Path(self.directory) / 'peer-feedback.csv'
        shutil.copy(log_feedback.FEEDBACK, self.path)

    def tearDown(self):
        shutil.rmtree(self.directory)

    def test_the_committed_file_has_a_header_and_no_rows(self):
        self.assertEqual(log_feedback.read_rows(log_feedback.FEEDBACK), [])
        self.assertIn('anonymous_session', log_feedback.fieldnames(log_feedback.FEEDBACK))

    def test_a_visit_is_appended_with_a_numbered_anonymous_session(self):
        row = log_feedback.append(ANSWERS, self.path, now=datetime(2026, 12, 2, 15, 30))
        self.assertEqual(row['anonymous_session'], 'visit-01')
        rows = log_feedback.read_rows(self.path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['visitor_words'], 'I would not eat that')
        self.assertTrue(rows[0]['task'].startswith('2026-12-02 15:30 — '))

    def test_visits_are_numbered_in_sequence_and_earlier_rows_survive(self):
        log_feedback.append(ANSWERS, self.path)
        second = log_feedback.append(ANSWERS | {'visitor_words': 'Useful'}, self.path)
        self.assertEqual(second['anonymous_session'], 'visit-02')
        rows = log_feedback.read_rows(self.path)
        self.assertEqual([r['anonymous_session'] for r in rows], ['visit-01', 'visit-02'])
        self.assertEqual(rows[0]['visitor_words'], 'I would not eat that')

    def test_a_comma_in_an_answer_does_not_break_the_file(self):
        log_feedback.append(ANSWERS | {'visitor_words': 'No, not for breakfast, no'}, self.path)
        self.assertEqual(log_feedback.read_rows(self.path)[0]['visitor_words'],
                         'No, not for breakfast, no')

    def test_every_question_maps_to_a_column_of_the_file(self):
        columns = set(log_feedback.fieldnames(log_feedback.FEEDBACK))
        self.assertTrue({key for key, _ in log_feedback.QUESTIONS} <= columns)

    def test_ask_collects_one_answer_per_question(self):
        replies = iter(['a', 'b', 'c', 'd', 'e', 'f', 'g'])
        answers = log_feedback.ask(prompt=lambda _: next(replies), out=io.StringIO())
        self.assertEqual(len(answers), len(log_feedback.QUESTIONS))
        self.assertEqual(answers['task'], 'a')

    def test_listing_an_empty_file_reports_no_visits(self):
        self.assertEqual(log_feedback.main(['--list', '--file', str(self.path)]), 0)

    def test_a_missing_file_is_created_with_the_header(self):
        fresh = Path(self.directory) / 'new' / 'peer-feedback.csv'
        log_feedback.append(ANSWERS, fresh)
        self.assertEqual(log_feedback.fieldnames(fresh), list(log_feedback.COLUMNS))
        self.assertEqual(len(log_feedback.read_rows(fresh)), 1)


if __name__ == '__main__':
    unittest.main()
