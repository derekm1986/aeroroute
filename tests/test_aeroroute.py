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
        self.assert_path('ALPHA J2 TWIN', 'ALPHA', 'TWIN on J2')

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
