"""Tests for the points that are drawn on the map."""
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, path_length, quietly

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

    def test_points_say_how_they_are_reached(self):
        points = map_points('KAAA ALPHA J1 CHARL DELTA KBBB')
        self.assertEqual([(point['name'], point['via']) for point in points], [
            ('KAAA', ''), ('ALPHA', 'direct'), ('BRAVO', 'J1'), ('CHARL', 'J1'), ('DELTA', 'direct'), ('KBBB', 'direct')])

    def test_sids_and_stars_are_named_on_the_point_after_them(self):
        points = map_points('KAAA HYLND7 ALPHA CHARL BDEGA4 KBBB')
        self.assertEqual([point['via'] for point in points], ['', 'HYLND7 (SID)', 'direct', 'BDEGA4 (STAR)'])

    def test_legs_add_up_to_the_total(self):
        points = map_points('KAAA ALPHA J1 CHARL')
        names = ['KAAA', 'ALPHA', 'BRAVO', 'CHARL']
        self.assertEqual([point['leg'] for point in points],
                         [0] + [round(path_length(*pair), 2) for pair in zip(names, names[1:])])
        self.assertEqual([point['total'] for point in points],
                         [round(path_length(*names[:count]), 2) for count in range(1, 5)])

    def test_route_that_fails_has_no_points(self):
        self.assertEqual(map_points('KAAA NOPE KBBB'), [])


if __name__ == '__main__':
    unittest.main()
