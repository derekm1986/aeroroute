# This file splices two coded departure routes (CDRs) together, to make new routes between two airports

from dataclasses import dataclass
from functools import lru_cache

from aeroroute import compute_route
from nav_objects import Coordinates
from parsers.cdr_parser import cdr_dict_maker
from route_map import add_distances, route_points
from vincenty import vincenty_indirect

DEFAULT_MIN_DISTANCE = 250  # nautical miles, CDRs are not spliced closer than this to the departure or arrival airport
LOWEST_MIN_DISTANCE = 100  # nautical miles, the web page does not accept less than this


@dataclass
class SplicedRoute:
    """
    a route that starts on one CDR and switches to another one where they go through the same two points
    """
    route_string: str
    distance: float
    points: list[dict]  # for the map and the details
    first_cdr: str
    second_cdr: str
    join_point: str


@dataclass
class ComputedRoute:
    """
    a route that works, with its airways turned into the points they go through
    """
    distance: float
    names: list[str]  # every item of the written route
    points: list[dict]  # every point the route goes through, for the map
    path: list[tuple]  # the same points as (name, latitude, longitude), to compare with other routes
    places: list[tuple]  # where each point is in names, and if it is only passed along an airway


def compute(route_string: str) -> ComputedRoute | None:
    """
    works out a route, None if it could not be computed
    """
    result = compute_route(route_string)
    if not result.ok:
        return None

    points = route_points(result.route)
    places = []
    for position, item in enumerate(result.route):
        if item.type == 'airway':
            places += [(position, True)] * len(item.points)
        elif item.latitude is not None:
            places.append((position, False))

    return ComputedRoute(
        distance=result.distance,
        names=[item.name for item in result.route],
        points=points,
        path=[(point['name'], point['latitude'], point['longitude']) for point in points],
        places=places,
    )


def splice_routes(departure: str, arrival: str, min_from_departure: float = DEFAULT_MIN_DISTANCE,
                  min_from_arrival: float = DEFAULT_MIN_DISTANCE) -> list[SplicedRoute]:
    """
    makes every new route from departure to arrival that two CDRs can be spliced into, shortest first
    :param min_from_departure: CDRs are not spliced closer than this to the departure airport, in nautical miles
    :param min_from_arrival: the same for the arrival airport
    """
    leaving, arriving = {}, {}
    for cdr_id, cdr in cdr_dict_maker().items():
        leaves = cdr.dep_airport == departure
        arrives = cdr.arr_airport == arrival
        if leaves or arrives:
            route = compute(cdr.route_string)
            if route is not None and leaves:
                leaving[cdr_id] = route
            if route is not None and arrives:
                arriving[cdr_id] = route

    kept = [leaving[cdr_id] for cdr_id in leaving if cdr_id in arriving]  # CDRs that already go all the way
    spliced = []
    for path, options in find_splices(leaving, arriving, min_from_departure, min_from_arrival).items():
        # there can be many ways to write the same path, use the shortest one that is computed as that path
        for names, first_id, second_id, join_point in sorted(options, key=lambda option: len(option[0])):
            route = compute(' '.join(names))
            if route is not None and tuple(route.path) == path:
                spliced.append((route, SplicedRoute(' '.join(names), route.distance, add_distances(route.points),
                                                    first_id, second_id, join_point)))
                break

    # shortest first, and the most detailed first if they are the same
    spliced.sort(key=lambda item: (item[0].distance, -len(item[0].path)))

    new_routes = []
    for route, spliced_route in spliced:
        if not any(same_path(route, other) for other in kept):
            kept.append(route)
            new_routes.append(spliced_route)

    return new_routes


def find_splices(leaving: dict, arriving: dict, min_from_departure: float, min_from_arrival: float) -> dict[tuple, list]:
    """
    finds where a leaving and an arriving route go through the same two points, one right after the other
    :return: the options for every spliced path, as (names, first CDR, second CDR, name of the point where they join)
    """
    pairs = {}  # two consecutive points: the arriving routes that go through them
    for second_id, second in arriving.items():
        for position in consecutive_points(second):
            pairs.setdefault(tuple(second.path[position:position + 2]), []).append((second_id, position))

    splices = {}
    for first_id, first in leaving.items():
        for position in consecutive_points(first):
            for second_id, second_position in pairs.get(tuple(first.path[position:position + 2]), []):
                if first_id == second_id:
                    continue
                second = arriving[second_id]
                path = tuple(first.path[:position] + second.path[second_position:])
                if len(set(path)) < len(path):  # skip routes that loop back to a point
                    continue
                for step in (0, 1):  # they can join at either of the two points
                    point = first.path[position + step]
                    if (distance_between(point, path[0]) >= min_from_departure and
                            distance_between(point, path[-1]) >= min_from_arrival):
                        splices.setdefault(path, []).extend(
                            (names, first_id, second_id, point[0])
                            for names in written_routes(first, position + step, second, second_position + step))

    return splices


def consecutive_points(route: ComputedRoute) -> list[int]:
    """
    lists every position in the path where a point is followed by another point, airports don't count
    """
    is_airport = [point['type'] == 'airport' for point in route.points]
    return [position for position in range(len(route.path) - 1)
            if not is_airport[position] and not is_airport[position + 1]]


def written_routes(first: ComputedRoute, first_position: int, second: ComputedRoute, second_position: int) -> list:
    """
    writes the route that follows first up to a point and second after it, the point can be partway along an airway
    """
    place, passed = first.places[first_position]
    start = first.names[:place + 1]
    if passed:  # leave the airway at the point
        start = start + [first.path[first_position][0]]

    place, passed = second.places[second_position]
    end = second.names[place if passed else place + 1:]

    options = [start + end]
    if len(start) > 1 and start[-2] == end[0]:  # still on the same airway, so the point doesn't have to be named
        options.append(start[:-2] + end)
    return options


@lru_cache(maxsize=None)
def distance_between(point: tuple, other: tuple) -> float:
    """
    straight line distance in nautical miles between two (name, latitude, longitude) points
    """
    return vincenty_indirect((Coordinates(str(point[1]), str(point[2])), Coordinates(str(other[1]), str(other[2]))))


def same_path(route: ComputedRoute, other: ComputedRoute) -> bool:
    """
    checks if two routes follow the same path, one of them may name more points along the way
    """
    if abs(route.distance - other.distance) >= 0.5:
        return False

    shorter, longer = sorted((route.path, other.path), key=len)
    remaining = iter(longer)
    return all(point in remaining for point in shorter)  # every point is there, in the same order
