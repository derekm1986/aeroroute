"""Tests for the distance web page."""
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, path_length, quietly

import flask_app  # type: ignore  # nav_fixtures puts src on the path


class DistancePageTests(unittest.TestCase):
    def setUp(self):
        self.client = flask_app.app.test_client()

    def submit(self, route):
        nav_data = FakeNavLibrary()
        with mock.patch.object(flask_app, 'aeroroute_input', lambda text: aeroroute.aeroroute_input(text, nav_data)):
            return quietly(lambda: self.client.post('/distance', data={'route': route}).text)

    def test_first_visit_shows_no_result(self):
        page = self.client.get('/distance').text
        self.assertNotIn('Distance in nm', page)
        self.assertNotIn('None', page)

    def test_distance_is_shown(self):
        distance = round(path_length('ALPHA', 'CHARL'), 2)
        self.assertIn(f'<p>Distance in nm: {distance}</p>', self.submit('alpha charl'))

    def test_reason_is_shown_when_there_is_no_distance(self):
        cases = {
            'KAAA NOPE KBBB': 'NOPE not found.',
            'ALPHA ALPHA': 'Multiple adjacent input found with name ALPHA - unable to compute.',
            'ALPHA J1 J2 DELTA': 'Adjacent airways found.  Unable to compute.',
            'ALPHA J1': 'Route cannot end with an airway',
        }
        for route, reason in cases.items():
            with self.subTest(route=route):
                page = self.submit(route)
                self.assertIn(f'<p>{reason}</p>', page)
                self.assertNotIn('Distance in nm', page)


if __name__ == '__main__':
    unittest.main()
