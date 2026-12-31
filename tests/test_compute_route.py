"""Tests for compute_route, which gives the same kind of answer for every route string."""
import contextlib
import dataclasses
import io
import json
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, nav_data_library, path_length, quietly


class ComputeRouteTests(unittest.TestCase):
    def compute(self, route):
        return quietly(aeroroute.compute_route, route, FakeNavLibrary())

    def assert_error(self, result, message):
        self.assertEqual((result.ok, result.distance, result.route, result.error), (False, None, None, message))

    def test_route_and_distance(self):
        result = self.compute('kaaa alpha1 alpha j1 delta delta2 kbbb')
        self.assertTrue(result.ok)
        self.assertIsNone(result.error)
        self.assertAlmostEqual(result.distance, path_length('KAAA', 'ALPHA', 'BRAVO', 'CHARL', 'DELTA', 'KBBB'),
                               delta=0.006)
        self.assertEqual([(item.name, item.type) for item in result.route],
                         [('KAAA', 'airport'), ('ALPHA1', 'SID'), ('ALPHA', 'point'), ('J1', 'airway'),
                          ('DELTA', 'point'), ('DELTA2', 'STAR'), ('KBBB', 'airport')])
        self.assertEqual((result.route[0].latitude, result.route[0].longitude), (40.0, -100.0))
        self.assertEqual([item.name for item in result.route[3].points], ['BRAVO', 'CHARL'])

    def test_route_shows_what_a_shared_name_was_read_as(self):
        self.assertEqual(self.compute('ALPHA J9 CHARL').route[1].type, 'airway')
        self.assertEqual(self.compute('KAAA J9 KBBB').route[1].type, 'point')

    def test_errors(self):
        cases = {
            'KAAA NOPE KBBB': 'NOPE not found.',
            'ALPHA J1': 'Route cannot end with an airway',
            'KAAA': 'A route needs at least two items.',
            '  ': 'A route needs at least two items.',
            '0.0/0.0 0.5/179.7': 'Unable to compute the distance.',  # almost opposite sides of the earth
        }
        for route, message in cases.items():
            with self.subTest(route=route):
                self.assert_error(self.compute(route), message)

    def test_unexpected_problems_are_errors(self):
        with mock.patch.object(aeroroute.utils, 'list_parser', side_effect=RuntimeError('boom')):
            self.assert_error(self.compute('KAAA KBBB'), 'Unexpected problem, see the log.')
        self.assert_error(self.compute(None), 'Unexpected problem, see the log.')

    def test_every_answer_has_the_cycle(self):
        for cycle, expected in ((FakeNavLibrary().cycle, '9901'), (None, None)):
            nav_data = FakeNavLibrary()
            nav_data.cycle = cycle
            for route in ('ALPHA CHARL', 'ALPHA NOPE', 'ALPHA', '', None):  # None is an unexpected problem
                with self.subTest(cycle=cycle, route=route):
                    self.assertEqual(aeroroute.compute_route(route, nav_data).cycle, expected)

    def test_missing_or_damaged_cycle_file_is_unknown(self):
        load_cycle = nav_data_library.NavDataLibrary.load_cycle
        with mock.patch('builtins.open', side_effect=FileNotFoundError):
            self.assertIsNone(load_cycle(None))
        for contents in ('not json', '{}', '{"cycle": "2612", "revision": "1", "validityPeriod": "soon"}'):
            with self.subTest(contents=contents), mock.patch('builtins.open', mock.mock_open(read_data=contents)):
                self.assertIsNone(load_cycle(None))

    def test_nothing_is_printed(self):
        # nobody reads the console when this runs in the background
        for route in ('KAAA J9 KBBB', 'KAAA J1 CHARL', 'ALPHA J9 DELTA', 'KAAA NOPE KBBB', 'ALPHA ALPHA', 'ALPHA J1 J2 DELTA'):
            with self.subTest(route=route), contextlib.redirect_stdout(io.StringIO()) as output:
                aeroroute.compute_route(route, FakeNavLibrary())
                self.assertEqual(output.getvalue(), '')

    def test_result_can_be_turned_into_json(self):
        data = json.loads(json.dumps(dataclasses.asdict(self.compute('ALPHA J1 CHARL'))))
        self.assertEqual(data['route'][1]['points'][0]['name'], 'BRAVO')


if __name__ == '__main__':
    unittest.main()
