"""Tests for splicing two CDRs together."""
import unittest
from unittest import mock

from tests.nav_fixtures import FakeNavLibrary, aeroroute, path_length, quietly

import cdr_handler  # type: ignore  # nav_fixtures puts src on the path
import flask_app  # type: ignore
import route_map  # type: ignore
import route_splicer  # type: ignore
from parsers import cdr_parser  # type: ignore


def with_cdrs(function, routes):
    """calls function with these routes as the only CDRs"""
    nav_data = FakeNavLibrary()
    cdrs = {cdr_id: cdr_parser.CDR(cdr_id, route.split()[0], route.split()[-1], route)
            for cdr_id, route in routes.items()}
    with mock.patch.object(route_splicer, 'cdr_dict_maker', return_value=cdrs), \
            mock.patch.object(cdr_handler, 'cdr_dict_maker', return_value=cdrs), \
            mock.patch.object(cdr_parser, 'aeroroute_input', lambda text: aeroroute.aeroroute_input(text, nav_data)), \
            mock.patch.object(route_map, 'compute_route', lambda text: aeroroute.compute_route(text, nav_data)), \
            mock.patch.object(route_splicer, 'compute_route', lambda text: aeroroute.compute_route(text, nav_data)):
        return quietly(function)


def splice(min_from_departure=0, min_from_arrival=0, **routes):
    """the fake airports are only 230 nm apart, so there is no minimum distance unless a test asks for one"""
    return with_cdrs(lambda: route_splicer.splice_routes('KAAA', 'KBBB', min_from_departure, min_from_arrival), routes)


def route_strings(**routes):
    return [route.route_string for route in splice(**routes)]


class SpliceTests(unittest.TestCase):
    def test_two_shared_points_make_a_new_route(self):
        new_routes = splice(ONE='KAAA ALPHA BRAVO MIX', TWO='MIX ALPHA BRAVO CHARL KBBB')
        self.assertEqual(len(new_routes), 1)
        self.assertEqual(new_routes[0].route_string, 'KAAA ALPHA BRAVO CHARL KBBB')
        self.assertEqual((new_routes[0].first_cdr, new_routes[0].second_cdr), ('ONE', 'TWO'))
        self.assertEqual(new_routes[0].join_point, 'ALPHA')
        self.assertAlmostEqual(new_routes[0].distance, path_length('KAAA', 'ALPHA', 'BRAVO', 'CHARL', 'KBBB'), places=1)
        self.assertEqual([point['name'] for point in new_routes[0].points], ['KAAA', 'ALPHA', 'BRAVO', 'CHARL', 'KBBB'])

    def test_one_shared_point_is_not_enough(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA BRAVO MIX', TWO='MIX BRAVO CHARL KBBB'), [])

    def test_shared_points_in_the_opposite_direction_are_not_spliced(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA BRAVO MIX', TWO='MIX BRAVO ALPHA CHARL KBBB'), [])

    def test_shared_points_must_be_consecutive_on_both_cdrs(self):
        cases = {
            'on neither': ('KAAA ALPHA BRAVO CHARL MIX', 'MIX ALPHA SOUTH CHARL KBBB'),
            'on the second': ('KAAA ALPHA BRAVO CHARL MIX', 'MIX ALPHA CHARL KBBB'),
            'on the first': ('KAAA ALPHA CHARL MIX', 'MIX ALPHA BRAVO CHARL KBBB'),
        }
        for only, (first, second) in cases.items():
            with self.subTest(consecutive=only):
                self.assertEqual(route_strings(ONE=first, TWO=second), [])

    def test_consecutive_points_can_have_an_airway_between_them(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA J1 CHARL MIX', TWO='MIX ALPHA J1 CHARL DELTA KBBB'),
                         ['KAAA ALPHA J1 CHARL DELTA KBBB'])

    def test_airways_are_compared_by_the_points_they_go_through(self):
        # J1 goes through BRAVO, so ALPHA and CHARL are not next to each other
        self.assertEqual(route_strings(ONE='KAAA ALPHA J1 CHARL MIX', TWO='MIX ALPHA CHARL DELTA KBBB'), [])
        # BRAVO and CHARL are next to each other on both, even though ONE does not name them
        self.assertEqual(route_strings(ONE='KAAA ALPHA J1 DELTA MIX', TWO='MIX BRAVO CHARL KBBB'),
                         ['KAAA ALPHA J1 CHARL KBBB'])

    def test_splice_partway_along_the_same_airway_names_it_once(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA J1 CHARL MIX', TWO='MIX BRAVO J1 DELTA KBBB'),
                         ['KAAA ALPHA J1 DELTA KBBB'])

    def test_same_path_as_an_existing_cdr_is_not_new(self):
        shared = {'ONE': 'KAAA ALPHA BRAVO MIX', 'TWO': 'MIX ALPHA BRAVO CHARL KBBB'}
        self.assertEqual(route_strings(**shared, SAME='KAAA ALPHA BRAVO CHARL KBBB'), [])
        self.assertEqual(route_strings(**shared, SAME_BY_AIRWAY='KAAA ALPHA J1 CHARL KBBB'), [])

    def test_the_same_splice_is_listed_once(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA BRAVO MIX', COPY='KAAA ALPHA BRAVO SOUTH MIX',
                                       TWO='MIX ALPHA BRAVO CHARL KBBB', BY_AIRWAY='MIX ALPHA BRAVO J1 CHARL KBBB'),
                         ['KAAA ALPHA BRAVO CHARL KBBB'])

    def test_every_route_is_listed_shortest_first(self):
        new_routes = splice(ONE='KAAA ALPHA BRAVO MIX', FAR='MIX ALPHA BRAVO SOUTH KBBB',
                            NEAR='MIX ALPHA BRAVO CHARL KBBB')
        self.assertEqual([route.route_string for route in new_routes],
                         ['KAAA ALPHA BRAVO CHARL KBBB', 'KAAA ALPHA BRAVO SOUTH KBBB'])

    def test_a_cdr_that_cannot_be_computed_is_skipped(self):
        self.assertEqual(route_strings(ONE='KAAA ALPHA BRAVO MIX', BAD='MIX ALPHA BRAVO NOPE KBBB'), [])


    def test_airports_need_all_four_letters(self):
        routes = {'ONE': 'KAAA ALPHA BRAVO MIX', 'TWO': 'MIX ALPHA BRAVO CHARL KBBB'}
        self.assertEqual(with_cdrs(lambda: route_splicer.splice_routes('AAA', 'BBB', 0, 0), routes), [])


    def test_minimum_distance_from_each_airport(self):
        # ALPHA is 46 nm from KAAA, BRAVO is 110 nm from KAAA and 149 nm from KBBB
        routes = {'ONE': 'KAAA ALPHA BRAVO MIX', 'TWO': 'MIX ALPHA BRAVO CHARL KBBB'}
        cases = {(40, 0): ['ALPHA'], (100, 0): ['BRAVO'], (120, 0): [], (100, 140): ['BRAVO'], (100, 160): []}
        for (from_departure, from_arrival), joins in cases.items():
            with self.subTest(from_departure=from_departure, from_arrival=from_arrival):
                new_routes = splice(from_departure, from_arrival, **routes)
                self.assertEqual([route.join_point for route in new_routes], joins)

    def test_the_default_is_250_nautical_miles(self):
        self.assertEqual(route_splicer.DEFAULT_MIN_DISTANCE, 250)
        routes = {'ONE': 'KAAA ALPHA BRAVO MIX', 'TWO': 'MIX ALPHA BRAVO CHARL KBBB'}
        self.assertEqual(with_cdrs(lambda: route_splicer.splice_routes('KAAA', 'KBBB'), routes), [])


class SplicerPageTests(unittest.TestCase):
    ROUTES = {'ONE': 'KAAA ALPHA BRAVO MIX', 'TWO': 'MIX ALPHA BRAVO CHARL KBBB'}

    def search(self, departure='KAAA', arrival='KBBB', routes=ROUTES, **filters):
        return with_cdrs(lambda: flask_app.app.test_client().post(
            '/routesplicer', data={'departure': departure, 'arrival': arrival,
                                   'min_from_departure': 100, 'min_from_arrival': 100, **filters}).text, routes)

    def test_new_routes_are_shown_with_a_map(self):
        page = self.search('kaaa ', 'kbbb')
        for text in ('Spliced routes<span class="count"> (1)</span>', 'KAAA ALPHA BRAVO CHARL KBBB',
                     'ONE<br>TWO<br>at BRAVO', '<div id="map">', 'There are no CDRs from KAAA to KBBB.'):
            self.assertIn(text, page)

    def test_existing_cdrs_are_shown_too(self):
        page = self.search(routes={**self.ROUTES, 'DIRECT': 'KAAA DELTA KBBB', 'BAD': 'KAAA NOPE KBBB'})
        self.assertIn('CDRs from KAAA to KBBB<span class="count"> (2)</span>', page)
        positions = [page.index(text) for text in ('>DIRECT<', 'NOPE not found.', '>BAD<', 'Spliced routes', 'at BRAVO')]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('data-route="0"', page)
        self.assertNotIn('data-route="1"', page)  # BAD has no map
        self.assertIn('data-route="2"', page)

    def test_existing_cdrs_are_shown_when_nothing_can_be_spliced(self):
        page = self.search(routes={'DIRECT': 'KAAA DELTA KBBB'})
        self.assertIn('>DIRECT<', page)
        self.assertIn('<div id="map">', page)
        self.assertIn('No CDRs can be spliced from KAAA to KBBB.', page)

    def test_airports_need_all_four_letters(self):
        page = self.search('AAA', 'BBB', routes={**self.ROUTES, 'DIRECT': 'KAAA DELTA KBBB'})
        self.assertNotIn('<table>', page)

    def test_filters_are_empty_by_default_and_stay_filled_in(self):
        page = flask_app.app.test_client().get('/routesplicer').text
        self.assertIn('name="contains" value=""', page)
        self.assertIn('name="does_not_contain" value=""', page)
        page = self.search(contains='bravo', does_not_contain='j1 delta')
        self.assertIn('name="contains" value="BRAVO"', page)
        self.assertIn('name="does_not_contain" value="J1 DELTA"', page)

    def test_minimum_distances_are_250_by_default_and_can_be_changed(self):
        boxes = 'name="min_from_departure" value="{}"', 'name="min_from_arrival" value="{}"'
        page = flask_app.app.test_client().get('/routesplicer').text
        for box in boxes:
            self.assertIn(box.format(250), page)
        page = self.search(min_from_departure='100', min_from_arrival='140')
        self.assertIn('at BRAVO', page)
        self.assertIn(boxes[0].format(100), page)
        self.assertIn(boxes[1].format(140), page)
        self.assertNotIn('at BRAVO', self.search(min_from_departure='140', min_from_arrival='100'))

    def test_button_resets_the_minimum_distances_to_250(self):
        page = self.search(min_from_departure='100', min_from_arrival='140')
        self.assertIn('id="reset-distances">Reset to 250</button>', page)
        self.assertIn('.value = 250;', page)

    def test_minimum_distances_cannot_be_below_100(self):
        page = self.search(min_from_departure='0', min_from_arrival='99')
        self.assertIn('name="min_from_departure" value="100" min="100"', page)
        self.assertIn('name="min_from_arrival" value="100" min="100"', page)
        self.assertIn('at BRAVO', page)
        self.assertNotIn('at ALPHA', page)  # 46 nm from KAAA

    def test_nothing_to_show_has_a_message(self):
        page = self.search('kbbb', 'kaaa')
        self.assertIn('There are no CDRs from KBBB to KAAA.', page)
        self.assertIn('No CDRs can be spliced from KBBB to KAAA.', page)
        self.assertNotIn('<div id="map">', page)

    def test_first_visit_shows_no_result(self):
        page = flask_app.app.test_client().get('/routesplicer').text
        self.assertNotIn('No CDRs can be spliced', page)
        self.assertNotIn('<table>', page)


if __name__ == '__main__':
    unittest.main()
