import unittest

try:
    from fastapi.testclient import TestClient
except ImportError:  # requirements-api.txt not installed
    TestClient = None


@unittest.skipIf(TestClient is None, 'needs requirements-api.txt')
class ApiChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from api.main import app
        cls.client = TestClient(app)
        cls.ham = cls.client.get('/products', params={'q': 'Jambon', 'aisle': 'prepared_meats'}).json()[0]
        cls.lentils = cls.client.get('/products', params={'q': 'lentilles', 'aisle': 'legumes'}).json()[0]

    def test_health_and_aisles(self):
        health = self.client.get('/health').json()
        self.assertEqual(health['status'], 'ok')
        aisles = self.client.get('/aisles').json()
        self.assertEqual(sum(a['groups'] for a in aisles), health['groups'])

    def test_product_lookup_and_unknown_barcode(self):
        found = self.client.get(f"/products/{self.ham['code']}").json()
        self.assertEqual(found['aisle'], 'prepared_meats')
        self.assertEqual(self.client.get('/products/0000000000000').status_code, 404)
        self.assertEqual(self.client.get('/products', params={'aisle': 'nope'}).status_code, 422)

    def test_alternatives_lower_co2(self):
        body = self.client.get(f"/products/{self.ham['code']}/alternatives", params={'objective': 'climate'}).json()
        for alt in body['alternatives']:
            self.assertLess(alt['co2_kg_per_kg_change'], 0)
            self.assertEqual(alt['aisle'], 'prepared_meats')

    def test_optimize_returns_a_receipt(self):
        request = {'items': [{'code': self.ham['code'], 'quantity': 200},
                             {'code': self.lentils['code'], 'quantity': 500, 'locked': True}],
                   'objective': 'climate', 'limits': {'max_changes': 2}}
        body = self.client.post('/baskets/optimize', json=request).json()
        self.assertEqual(body['status'], 'optimal')
        self.assertLessEqual(body['receipt']['co2_kg']['after'], body['receipt']['co2_kg']['before'])
        self.assertFalse(body['receipt']['lines'][1]['changed'])

    def test_invalid_baskets_are_refused(self):
        self.assertEqual(self.client.post('/baskets/optimize', json={'items': []}).status_code, 422)
        twice = {'items': [{'code': self.ham['code'], 'quantity': 1}] * 2}
        self.assertEqual(self.client.post('/baskets/optimize', json=twice).status_code, 422)
        impossible = {'items': [{'code': self.ham['code'], 'quantity': 100}],
                      'limits': {'min_proteins_g': 10000}}
        self.assertEqual(self.client.post('/baskets/optimize', json=impossible).json()['status'], 'infeasible')


if __name__ == '__main__':
    unittest.main()


@unittest.skipIf(TestClient is None, 'needs requirements-api.txt')
class WeekPlannerApiChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from api.main import app
        cls.client = TestClient(app)

    def test_foods_and_personas(self):
        lentils = self.client.get('/foods', params={'q': 'lentil', 'role': 'protein'}).json()
        self.assertTrue(lentils and all('protein' in f['roles'] for f in lentils))
        self.assertEqual({p['id'] for p in self.client.get('/personas').json()},
                         {'omnivore', 'mediterranean', 'student'})

    def test_optimize_a_week_and_reject_unknown_codes(self):
        answer = self.client.post('/plans/optimize', json={'persona': 'mediterranean', 'max_changes': None}).json()
        self.assertIn(answer['status'], ('optimal', 'feasible'))
        self.assertEqual(answer['nutrition']['below'], [])
        self.assertGreater(answer['uncertainty']['probability_saving'], 0.5)
        bad = self.client.post('/plans/optimize', json={'usual_week': [
            {'day': 'Mon', 'meal': 'lunch', 'slot': 'protein', 'code': 'nope', 'grams': 100}]})
        self.assertEqual(bad.status_code, 422)
