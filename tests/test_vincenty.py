import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from nav_objects import Coordinates
from vincenty import _cached_distance, vincenty_indirect


class VincentyCacheTests(unittest.TestCase):
    def setUp(self):
        _cached_distance.cache_clear()
        self.addCleanup(_cached_distance.cache_clear)

    def test_equal_coordinates_share_a_distance(self):
        for _ in range(2):
            pair = Coordinates('42.3656', '-71.0096'), Coordinates('40.6413', '-73.7781')
            self.assertEqual(vincenty_indirect(pair), 162.064188)

        info = _cached_distance.cache_info()
        self.assertEqual(info.hits, 1)
        self.assertEqual(info.misses, 1)
        self.assertEqual(info.maxsize, 1_000_000)

    def test_changed_endpoint_uses_a_new_entry(self):
        start = Coordinates('42', '-71')
        self.assertEqual(vincenty_indirect((start, start)), 0.0)
        self.assertGreater(vincenty_indirect((start, Coordinates('42', '-72'))), 0.0)
        self.assertEqual(_cached_distance.cache_info().misses, 2)

    def test_headings_preserve_signed_zero(self):
        for longitude, expected in [(0.0, 180.0), (-0.0, -180.0)]:
            pair = Coordinates(10.0, 0.0), Coordinates(5.0, longitude)
            distance = vincenty_indirect(pair)
            self.assertEqual(vincenty_indirect(pair, heading=True), (distance, expected, expected))
        self.assertEqual(_cached_distance.cache_info().hits, 1)
