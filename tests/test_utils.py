"""Tests for the route parsing helpers and the distance formula."""
import unittest

from tests.nav_fixtures import FakeNavLibrary, nav_objects, quietly, vincenty_indirect

import utils  # type: ignore  # nav_fixtures puts src on the path


class ListParserTests(unittest.TestCase):
    def parse(self, route):
        return quietly(utils.list_parser, route.split(), FakeNavLibrary())

    def test_sid_and_star_are_recognized(self):
        elements = self.parse('KAAA ALPHA1 ALPHA DELTA DELTA2 KBBB').elements
        self.assertEqual(str(elements[1]), 'ALPHA1 *** terminal procedure * SID')
        self.assertEqual(str(elements[4]), 'DELTA2 *** terminal procedure * STAR')

    def test_procedure_must_be_next_to_an_airport(self):
        # the first case used to wrap around and treat the last element as the previous one
        cases = {'ALPHA1 ALPHA KBBB': 'ALPHA1 not found.',
                 'ALPHA BRAVO1 CHARL': 'BRAVO1 not found.',
                 'KAAA ALPHA ALPHA1': 'ALPHA1 not found.'}
        for route, message in cases.items():
            with self.subTest(route=route):
                self.assertEqual(self.parse(route), message)

    def test_bad_manual_waypoint_is_rejected(self):
        self.assertEqual(self.parse('ALPHA FOO/BAR'), 'FOO/BAR not found.')


class ManualWaypointTests(unittest.TestCase):
    def test_valid_formats(self):
        cases = {
            '50.5/-120.5': (50.5, -120.5),
            '50/-120': (50, -120),
            '5029N/05120W': (50.483333, -51.333333),
            '3345S/15110E': (-33.75, 151.166667),
            '9000N/18000W': (90, -180),
        }
        for text, (latitude, longitude) in cases.items():
            with self.subTest(text=text):
                waypoint = utils.manual_waypoint_maker(text)
                self.assertAlmostEqual(float(waypoint.coordinates.latitude), latitude, places=6)
                self.assertAlmostEqual(float(waypoint.coordinates.longitude), longitude, places=6)
                self.assertIn(text, str(waypoint))

    def test_bad_input_is_rejected(self):
        for text in ('FOO/BAR', '50.5/ABC', 'NAN/1.0', '50.5/', '1.0/2.0/3.0',  # not coordinates
                     '95.0/-120.0', '50.0/-180.1', '9500N/05120W', '9001N/05120W',  # out of range
                     '5060N/05120W', '5029N/5120W', '5029E/05120N'):  # bad minutes, missing zero, swapped
            with self.subTest(text=text):
                self.assertIsNone(utils.manual_waypoint_maker(text))


class TerminalProcedureRecognizerTests(unittest.TestCase):
    def test_patterns(self):
        cases = {'ABC1': True, 'ABCDE1': True, 'ABCDE1A': True,
                 'AB1': False, 'ABCDEF1': False, 'ABCDE': False, 'ABCDE12': False, 'J4': False}
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(utils.terminal_procedure_recognizer(name), expected)


class CoordinatesTests(unittest.TestCase):
    def test_out_of_range_is_rejected(self):
        for latitude, longitude in (('90.1', '0'), ('-90.1', '0'), ('0', '180.1'), ('0', '-180.1')):
            with self.subTest(latitude=latitude, longitude=longitude):
                with self.assertRaises(TypeError):
                    nav_objects.Coordinates(latitude, longitude)


class VincentyTests(unittest.TestCase):
    def test_published_distances(self):
        cases = [  # expected values in meters
            ('one degree along the equator', ('0', '0'), ('0', '1'), 111319.491),
            ('Flinders Peak to Buninyong', ('-37.95103342', '144.42486789'), ('-37.65282114', '143.92649553'),
             54972.271),
        ]
        for name, start, end, meters in cases:
            with self.subTest(name):
                pair = (nav_objects.Coordinates(*start), nav_objects.Coordinates(*end))
                self.assertAlmostEqual(vincenty_indirect(pair), meters / 1852, places=5)

    def test_same_point_is_zero(self):
        here = nav_objects.Coordinates('40.0', '-100.0')
        self.assertEqual(vincenty_indirect((here, here)), 0.0)


if __name__ == '__main__':
    unittest.main()
