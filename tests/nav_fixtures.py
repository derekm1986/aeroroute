"""
Small fake nav library shared by the tests, so they don't need the AIRAC files.

Everything is laid out west to east along 40N, except BRAVO, which is at 41N so
that following airway J1 is longer than going direct:

    KAAA --- ALPHA --- BRAVO --- CHARL --- DELTA --- KBBB
    -100      -99       -98       -97       -96      -95
"""
import contextlib
import io
import logging
import os
import sys
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

import nav_data_library  # type: ignore
import nav_objects  # type: ignore
from parsers.cycle_parser import Cycle  # type: ignore
from vincenty import vincenty_indirect  # type: ignore

# importing aeroroute loads the real AIRAC files and overwrites aeroroute.log, so block both
with mock.patch.object(nav_data_library, 'NavDataLibrary'), mock.patch.object(logging, 'basicConfig'):
    import aeroroute  # type: ignore

logging.disable(logging.CRITICAL)  # keep expected warnings out of the test output

POSITIONS = {
    'KAAA': ('40.0', '-100.0'),
    'ALPHA': ('40.0', '-99.0'),
    'BRAVO': ('41.0', '-98.0'),
    'CHARL': ('40.0', '-97.0'),
    'DELTA': ('40.0', '-96.0'),
    'KBBB': ('40.0', '-95.0'),
    'DUP near': ('40.0', '-98.5'),
    'DUP far': ('10.0', '10.0'),
    'TWIN near': ('40.0', '-98.0'),
    'TWIN on J2': ('45.0', '-98.0'),
    'MIX': ('40.0', '-97.5'),
    'J9': ('42.0', '-98.0'),
    'PAIR': ('41.0', '-97.5'),
    'SPLIT far': ('-30.0', '150.0'),
    'SPLIT near': ('40.0', '-98.2'),
    'SOUTH': ('-31.0', '151.0'),
}


def coordinates(name):
    return nav_objects.Coordinates(*POSITIONS[name])


def point(name, airways=()):
    new_point = nav_objects.PointInSpace(name.split()[0], coordinates(name), 'waypoint')
    for airway_name in airways:
        new_point.add_available_airway(airway_name)
    return new_point


def airway(identifier, *names):
    new_airway = nav_objects.Airway(identifier)
    new_airway.set_waypoints([point(name) for name in names])
    return new_airway


def ambiguous(ambiguous_class, first, second):
    item = ambiguous_class(first.identifier, first)
    item.add_possibility(second)
    return item


class FakeNavLibrary:
    def __init__(self):
        self.cycle = Cycle('9901', '1', date(2000, 1, 1), date(2999, 12, 31))
        entry = nav_objects.NavDictEntry
        entries = [entry(name, airports=nav_objects.Airport(name, coordinates(name))) for name in ('KAAA', 'KBBB')]
        entries += [entry(name, points_in_space=point(name)) for name in ('ALPHA', 'BRAVO', 'CHARL', 'DELTA', 'SOUTH')]
        entries += [
            entry('J1', airways=airway('J1', 'ALPHA', 'BRAVO', 'CHARL', 'DELTA')),
            entry('J2', airways=airway('J2', 'ALPHA', 'TWIN on J2', 'DELTA')),
            # same airway name in two places, only the second one touches ALPHA and CHARL
            entry('V1', airways=ambiguous(nav_objects.AmbiguousAirway,
                                          airway('V1', 'KBBB', 'DELTA'),
                                          airway('V1', 'ALPHA', 'BRAVO', 'CHARL'))),
            # same point name in two places
            entry('DUP', points_in_space=ambiguous(nav_objects.AmbiguousPoint, point('DUP far'), point('DUP near'))),
            entry('TWIN', points_in_space=ambiguous(nav_objects.AmbiguousPoint,
                                                    point('TWIN near'), point('TWIN on J2', ['J2']))),
            # two nav aids listed at the same spot, both on J3, like the NDB and DME at EHM
            entry('PAIR', points_in_space=ambiguous(nav_objects.AmbiguousPoint,
                                                    point('PAIR', ['J3']), point('PAIR', ['J3']))),
            entry('J3', airways=airway('J3', 'ALPHA', 'PAIR', 'DELTA')),
            # same point name and same airway name, in two different parts of the world
            entry('SPLIT', points_in_space=ambiguous(nav_objects.AmbiguousPoint,
                                                     point('SPLIT far', ['W1', 'L1', 'L2']),
                                                     point('SPLIT near', ['W1', 'L1']))),
            entry('W1', airways=ambiguous(nav_objects.AmbiguousAirway,
                                          airway('W1', 'SPLIT far', 'SOUTH'),
                                          airway('W1', 'SPLIT near', 'CHARL'))),
            # one airway that goes over both of them, like BNA on A411
            entry('L1', airways=airway('L1', 'SPLIT near', 'CHARL', 'DELTA', 'SPLIT far')),
            entry('L2', airways=airway('L2', 'SOUTH', 'SPLIT far')),
            # one name shared by a point and an airway, like J4
            entry('J9', points_in_space=point('J9'), airways=airway('J9', 'ALPHA', 'BRAVO', 'CHARL')),
            # one name shared by an airport and a point
            entry('MIX', airports=nav_objects.Airport('MIX', coordinates('MIX')), points_in_space=point('MIX')),
        ]
        self.combined_dict_entries = {item._identifier: item for item in entries}


def quietly(function, *args):
    """calls function with its console output hidden"""
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args)


def path_length(*names):
    """distance in nm along the named positions"""
    return sum(vincenty_indirect((coordinates(a), coordinates(b))) for a, b in zip(names, names[1:]))
