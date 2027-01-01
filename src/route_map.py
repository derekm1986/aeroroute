# This file lists the points of a route, so the web pages can draw it on a map and show its details

from aeroroute import compute_route
from nav_objects import Coordinates
from vincenty import vincenty_indirect


def map_points(route_string: str) -> list[dict]:
    """
    lists every point the route goes through in order, empty if the route could not be computed
    """
    return add_distances(route_points(compute_route(route_string).route or []))


def route_points(route) -> list[dict]:
    """
    lists every point that a route from compute_route goes through, in order
    """
    points = []
    via = ''  # how the next point is reached, nothing for the first one

    for item in route:
        if item.type == 'airway':
            points += [map_point(point.name, 'passed', point, item.name) for point in item.points]
            via = item.name
        elif item.latitude is not None:
            points.append(map_point(item.name, item.type, item, via))
            via = 'direct'
        else:  # SIDs and STARs have no location
            via = f'{item.name} ({item.type})'

    return points


def map_point(name: str, kind: str, place, via: str) -> dict:
    return {'name': name, 'type': kind, 'latitude': float(place.latitude), 'longitude': float(place.longitude), 'via': via}


def add_distances(points: list[dict]) -> list[dict]:
    """
    adds the distance from the previous point (leg) and from the start of the route (total), in nautical miles
    """
    total = 0
    previous = None
    detailed = []

    for point in points:
        place = Coordinates(str(point['latitude']), str(point['longitude']))
        leg = vincenty_indirect((previous, place)) if previous else 0
        total += leg
        detailed.append({**point, 'leg': round(leg, 2), 'total': round(total, 2)})
        previous = place

    return detailed
