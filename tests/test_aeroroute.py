"""End-to-end tests: a route string goes in, a distance or error message comes out."""
import unittest

from tests.nav_fixtures import FakeNavLibrary, aeroroute, path_length, quietly


class RouteTestCase(unittest.TestCase):
    def setUp(self):
        self.nav_data = FakeNavLibrary()

    def run_route(self, route):
        return quietly(aeroroute.aeroroute_input, route, self.nav_data)

    def assert_path(self, route, *names):
        self.assertAlmostEqual(self.run_route(route), path_length(*names), delta=0.006)


class DistanceTests(RouteTestCase):
    def test_direct_route(self):
        self.assert_path('KAAA ALPHA KBBB', 'KAAA', 'ALPHA', 'KBBB')

    def test_airway_includes_intermediate_points(self):
        self.assert_path('KAAA ALPHA J1 CHARL KBBB', 'KAAA', 'ALPHA', 'BRAVO', 'CHARL', 'KBBB')

    def test_airway_flown_backwards(self):
        self.assert_path('CHARL J1 ALPHA', 'CHARL', 'BRAVO', 'ALPHA')

    def test_flying_airway_backwards_does_not_change_nav_data(self):
        self.run_route('CHARL J1 ALPHA')
        self.assert_path('ALPHA J1 CHARL', 'ALPHA', 'BRAVO', 'CHARL')

    def test_sid_and_star_add_no_distance(self):
        self.assert_path('KAAA ALPHA1 ALPHA DELTA DELTA2B KBBB', 'KAAA', 'ALPHA', 'DELTA', 'KBBB')

    def test_decimal_waypoints(self):
        self.assert_path('40.0/-100.0 40.0/-99.0', 'KAAA', 'ALPHA')

    def test_degrees_minutes_waypoints(self):
        self.assert_path('4000N/10000W 4000N/09900W', 'KAAA', 'ALPHA')


class AmbiguityTests(RouteTestCase):
    def test_ambiguous_point_uses_shortest_path(self):
        self.assert_path('ALPHA DUP CHARL', 'ALPHA', 'DUP near', 'CHARL')

    def test_ambiguous_point_at_either_end(self):
        self.assert_path('DUP CHARL', 'DUP near', 'CHARL')
        self.assert_path('CHARL DUP', 'CHARL', 'DUP near')

    def test_airway_chooses_point_even_if_farther(self):
        cases = {
            'TWIN J2 DELTA': ('TWIN on J2', 'DELTA'),  # first in the route
            'ALPHA J2 TWIN': ('ALPHA', 'TWIN on J2'),  # last in the route
            'ALPHA J2 TWIN KBBB': ('ALPHA', 'TWIN on J2', 'KBBB'),  # airway before it
            'KAAA TWIN J2 DELTA': ('KAAA', 'TWIN on J2', 'DELTA'),  # airway after it
            'ALPHA J2 TWIN J2 DELTA': ('ALPHA', 'TWIN on J2', 'DELTA'),  # airway on both sides
        }
        for route, path in cases.items():
            with self.subTest(route=route):
                self.assert_path(route, *path)

    def test_two_nav_aids_at_the_same_spot_on_an_airway(self):
        # used to crash, because both nav aids matched the airway
        cases = {
            'PAIR J3 DELTA': ('PAIR', 'DELTA'),
            'ALPHA J3 PAIR': ('ALPHA', 'PAIR'),
            'ALPHA J3 PAIR KBBB': ('ALPHA', 'PAIR', 'KBBB'),
            'KAAA PAIR J3 DELTA': ('KAAA', 'PAIR', 'DELTA'),
            'ALPHA J3 PAIR J3 DELTA': ('ALPHA', 'PAIR', 'DELTA'),
            'ALPHA J3 DELTA': ('ALPHA', 'PAIR', 'DELTA'),  # not named in the route
        }
        for route, path in cases.items():
            with self.subTest(route=route):
                self.assert_path(route, *path)

    def test_same_name_in_two_places_on_an_airway_is_refused(self):
        # picking one would be a guess, and a wrong guess gives a wrong distance
        cases = {
            'SPLIT L1 CHARL': 'Unable to connect airway(s).  Cannot continue.',
            'CHARL L1 SPLIT': 'Unable to connect airway(s).  Cannot continue.',
            'KAAA SPLIT L1 CHARL KBBB': 'Unable to connect airway(s).  Cannot continue.',
        }
        for route, message in cases.items():
            with self.subTest(route=route):
                self.assertEqual(self.run_route(route), message)

    def test_connection_settles_the_airway_and_both_points(self):
        cases = {
            'SPLIT W1 CHARL': ('SPLIT near', 'CHARL'),
            'CHARL W1 SPLIT': ('CHARL', 'SPLIT near'),
            'SPLIT W1 SOUTH': ('SPLIT far', 'SOUTH'),
            'CHARL L1 SPLIT L2 SOUTH': ('CHARL', 'DELTA', 'SPLIT far', 'SOUTH'),  # L2 settles SPLIT for L1
        }
        for route, path in cases.items():
            with self.subTest(route=route):
                self.assert_path(route, *path)

    def test_name_shared_by_point_and_airway(self):
        cases = {
            'ALPHA J9 CHARL': ('ALPHA', 'BRAVO', 'CHARL'),  # connects on both sides
            'KAAA CHARL J9 ALPHA KBBB': ('KAAA', 'CHARL', 'BRAVO', 'ALPHA', 'KBBB'),
            'KAAA J9 KBBB': ('KAAA', 'J9', 'KBBB'),  # doesn't connect
            'J9 CHARL': ('J9', 'CHARL'),
        }
        for route, path in cases.items():
            with self.subTest(route=route):
                self.assert_path(route, *path)

    def test_name_shared_by_point_and_airway_is_refused_if_one_side_connects(self):
        # the airway was meant, but the entry or exit is wrong
        for route in ('ALPHA J9 DELTA', 'DELTA J9 ALPHA', 'KAAA J9 CHARL', 'KAAA ALPHA J9 DELTA KBBB'):
            with self.subTest(route=route):
                self.assertEqual(self.run_route(route), 'Unable to connect airway(s).  Cannot continue.')

    def test_direction_on_an_airway_with_the_same_name_twice(self):
        # L2 leads into the far SPLIT, the direction along L1 used to be worked out from the near one
        self.assert_path('SOUTH L2 SPLIT L1 CHARL', 'SOUTH', 'SPLIT far', 'DELTA', 'CHARL')

    def test_ambiguous_airway_uses_neighboring_points(self):
        self.assert_path('ALPHA V1 CHARL', 'ALPHA', 'BRAVO', 'CHARL')

    def test_name_shared_by_airport_and_point_is_a_point_mid_route(self):
        self.assert_path('KAAA MIX KBBB', 'KAAA', 'MIX', 'KBBB')


class SingleItemTests(RouteTestCase):
    def test_found(self):
        self.assertIs(self.run_route('ALPHA'), self.nav_data.combined_dict_entries['ALPHA'])

    def test_not_found(self):
        self.assertEqual(self.run_route('NOPE'), 'NOPE not found.')


class InvalidRouteTests(RouteTestCase):
    def test_error_messages(self):
        cannot_connect = 'Unable to connect airway(s).  Cannot continue.'
        cases = {
            'J1 ALPHA': 'Route cannot start with an airway',
            'ALPHA J1': 'Route cannot end with an airway',
            'ALPHA KAAA CHARL': 'Airport cannot be an intermediate route element.',
            'KAAA J1 CHARL': cannot_connect,  # entry point is not on the airway
            'ALPHA J1 KBBB': cannot_connect,  # exit point is not on the airway
            'KAAA V1 CHARL': 'Unable to deambiguate airway(s).  Cannot continue.',
            'ALPHA J1 J2 DELTA': 'Adjacent airways found.  Unable to compute.',
            'ALPHA ALPHA': 'Multiple adjacent input found with name ALPHA - unable to compute.',
            'ALPHA NOPE CHARL': 'NOPE not found.',
            'ALPHA NOPE FOO/BAR': 'NOPE, FOO/BAR not found.',
        }
        for route, message in cases.items():
            with self.subTest(route=route):
                self.assertEqual(self.run_route(route), message)


if __name__ == '__main__':
    unittest.main()
