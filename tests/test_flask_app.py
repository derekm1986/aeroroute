"""Tests for the web pages."""
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, path_length, quietly

import cdr_handler  # type: ignore  # nav_fixtures puts src on the path
import flask_app  # type: ignore
import route_map  # type: ignore
from parsers import cdr_parser  # type: ignore


class DistancePageTests(unittest.TestCase):
    def setUp(self):
        self.client = flask_app.app.test_client()

    def submit(self, route):
        nav_data = FakeNavLibrary()
        with mock.patch.object(flask_app, 'aeroroute_input', lambda text: aeroroute.aeroroute_input(text, nav_data)), \
                mock.patch.object(route_map, 'compute_route', lambda text: aeroroute.compute_route(text, nav_data)):
            return quietly(lambda: self.client.post('/distance', data={'route': route}).text)

    def test_first_visit_shows_no_result(self):
        page = self.client.get('/distance').text
        self.assertNotIn('class="distance"', page)
        self.assertNotIn('class="result', page)
        self.assertNotIn('None', page)

    def test_distance_is_shown(self):
        distance = path_length('ALPHA', 'CHARL')
        self.assertIn(f'<p class="distance">{distance:,.2f} nm</p>', self.submit('alpha charl'))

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
                self.assertIn(f'<p class="result error">{reason}</p>', page)
                self.assertNotIn('class="distance"', page)

    def test_map_is_shown_only_with_a_distance(self):
        self.assertIn('<div id="map">', self.submit('ALPHA CHARL'))
        for route in ('KAAA NOPE KBBB', 'ALPHA'):
            with self.subTest(route=route):
                self.assertNotIn('<div id="map">', self.submit(route))


class CdrPageTests(unittest.TestCase):
    def search(self, departure, arrival):
        nav_data = FakeNavLibrary()
        routes = {'BAD': 'KAAA NOPE KBBB', 'LONG': 'KAAA ALPHA J1 CHARL KBBB', 'SHORT': 'KAAA KBBB'}
        cdrs = {cdr_id: cdr_parser.CDR(cdr_id, 'KAAA', 'KBBB', route) for cdr_id, route in routes.items()}

        with mock.patch.object(cdr_handler, 'cdr_dict_maker', return_value=cdrs), \
                mock.patch.object(cdr_parser, 'aeroroute_input', lambda text: aeroroute.aeroroute_input(text, nav_data)), \
                mock.patch.object(route_map, 'compute_route', lambda text: aeroroute.compute_route(text, nav_data)):
            response = quietly(lambda: flask_app.app.test_client().post(
                '/cdr', data={'departure': departure, 'arrival': arrival}))

        self.assertEqual(response.status_code, 200)
        return response.text

    def test_routes_that_fail_are_listed_last(self):
        page = self.search('kaaa', 'kbbb')
        positions = [page.index(text) for text in ('SHORT', 'LONG', 'BAD', 'NOPE not found.')]
        self.assertEqual(positions, sorted(positions))

    def test_search_stays_filled_in(self):
        page = self.search('kaaa', 'kbbb')
        self.assertIn('value="KAAA"', page)
        self.assertIn('value="KBBB"', page)

    def test_only_routes_that_work_can_be_shown_on_the_map(self):
        page = self.search('kaaa', 'kbbb')
        self.assertIn('<div id="map">', page)
        self.assertIn('<button type="button">SHORT</button>', page)
        self.assertIn('<button type="button">LONG</button>', page)
        self.assertNotIn('<button type="button">BAD</button>', page)

    def test_no_matches_shows_a_message(self):
        self.assertIn('No CDRs found from KAAA to ZZZZ.', self.search('kaaa', 'zzzz'))

    def test_first_visit_shows_no_result(self):
        page = flask_app.app.test_client().get('/cdr').text
        self.assertNotIn('No CDRs found', page)
        self.assertNotIn('<table>', page)


if __name__ == '__main__':
    unittest.main()
