# This file lists the points of a route, so the web pages can draw it on a map

from aeroroute import compute_route


def map_points(route_string: str) -> list[dict]:
    """
    lists every point the route goes through in order, empty if the route could not be computed
    """
    points = []

    for item in compute_route(route_string).route or []:
        if item.type == 'airway':
            points += [map_point(point.name, 'passed', point) for point in item.points]
        elif item.latitude is not None:  # SIDs and STARs have no location
            points.append(map_point(item.name, item.type, item))

    return points


def map_point(name: str, kind: str, place) -> dict:
    return {'name': name, 'type': kind, 'latitude': float(place.latitude), 'longitude': float(place.longitude)}
