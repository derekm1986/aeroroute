"""Tests for the points that are drawn on the map."""
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, quietly

import route_map  # type: ignore  # nav_fixtures puts src on the path


def map_points(route):
    nav_data = FakeNavLibrary()
    with mock.patch.object(route_map, 'compute_route', lambda text: aeroroute.compute_route(text, nav_data)):
        return quietly(lambda: route_map.map_points(route))


class MapPointsTests(unittest.TestCase):
    def test_points_passed_along_an_airway_are_included_in_order(self):
        points = map_points('KAAA ALPHA J1 CHARL KBBB')
        self.assertEqual([(point['name'], point['type']) for point in points], [
            ('KAAA', 'airport'), ('ALPHA', 'point'), ('BRAVO', 'passed'), ('CHARL', 'point'), ('KBBB', 'airport')])

    def test_points_have_coordinates(self):
        point = map_points('5029N/05120W ALPHA')[0]
        self.assertAlmostEqual(point['latitude'], 50.4833, places=3)
        self.assertAlmostEqual(point['longitude'], -51.3333, places=3)

    def test_route_that_fails_has_no_points(self):
        self.assertEqual(map_points('KAAA NOPE KBBB'), [])


if __name__ == '__main__':
    unittest.main()
