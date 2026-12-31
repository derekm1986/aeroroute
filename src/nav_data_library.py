from parsers import airports_parser
from parsers import navaids_parser
from parsers import waypoints_parser
from parsers import ats_parser
from parsers import cycle_parser
import logging
import nav_objects


class NavDataLibrary(object):
    """
    Holds functionality for Nav Data, along with some functionality

    Can I change this to return a dictionary value regardless of type?  This could help when
    there are multiple types of possiblities?

    Also change to make variables more private?
    """
    def __init__(self):
        logging.info("Loading airports into memory")
        self._airport_dict = airports_parser.airport_dict_maker()
        logging.info("Airports loaded into memory")  # loading airports was successful

        logging.info("Loading NAVAIDs into memory")
        self._navaid_dict = navaids_parser.navaid_dict_maker()
        logging.info("NAVAIDs loaded into memory")  # loading NAVAIDs was successful

        logging.info("Loading waypoints into memory")
        self._waypoint_dict = waypoints_parser.waypoint_dict_maker()
        logging.info("Waypoints loaded into memory")  # loading elements was successful

        logging.info("Loading airways into memory")
        self._airway_dict = ats_parser.airway_dict_maker()
        logging.info("Airways loaded into memory")  # loading airways was successful

        logging.info("Combining NAVAID and waypoint dictionaries")
        self._points_in_space_dict = self.points_in_space_dict_combiner()
        logging.info("NAVAID and waypoint dictionaries combined")  # dictionary combination was successful
        
        logging.info("Adding airway references to combined dictionary")
        self.airway_matcher()
        logging.info("Airway references added to combined dictionary")  # reference matching was successful

        logging.info("Combining everything into one single dictionary")
        self._combined_dict = self.combined_dict_creator()

        self._cycle = self.load_cycle()

        logging.info("NAV data loading complete")

    def load_cycle(self) -> cycle_parser.Cycle | None:
        """
        reads which AIRAC cycle the nav data is from, routes still work without it
        :return: Cycle, or None if the file is missing or can't be read
        """
        try:
            return cycle_parser.cycle_maker()
        except (OSError, KeyError, ValueError):
            logging.exception("Unable to read the AIRAC cycle")
            return None

    def points_in_space_dict_combiner(self):
        """
        combines waypoint_dict and navaid_dict into one dictionary
        :return: points_in_space_dict
        """

        points_in_space_dict = self._navaid_dict.copy()

        for key, val in self._waypoint_dict.items():
            if key in points_in_space_dict:
                # the entry is already in points_in_space_dict
                if type(points_in_space_dict[key]) is nav_objects.AmbiguousPoint:
                    # points_in_space_dict already has AmbiguousPoint
                    if type(val) is nav_objects.AmbiguousPoint:
                        # must add AmbiguousPoint to AmbiguousPoint
                        points_in_space_dict[key].add_possibility(self._waypoint_dict[key].possibilities)
                    else:
                        # must add PointInSpace to AmbiguousPoint
                        points_in_space_dict[key].add_possibility(self._waypoint_dict[key])
                else:
                    # points_in_space_dict contains a PointInSpace
                    if type(val) is nav_objects.AmbiguousPoint:
                        # Adding AmbiguousPoint to a PointInSpace, make a new AmbiguousPoint
                        original_point_in_space = points_in_space_dict[key]
                        points_in_space_dict[key] = val
                        points_in_space_dict[key].add_possibility(original_point_in_space)
                    else:
                        # Adding PointInSpace to a PointInSpace
                        points_in_space_dict[key] = nav_objects.AmbiguousPoint(key, points_in_space_dict[key])
                        points_in_space_dict[key].add_possibility(val)
            else:
                # the entry is not yet in points_in_space_dict, so just add it
                points_in_space_dict[key] = val

        return points_in_space_dict

    def airway_matcher(self) -> None:
        """
        adds airway references into the points_in_space_dict
        :return: None
        """
        for airway_names in self._airway_dict.values():
            if isinstance(airway_names, nav_objects.AmbiguousAirway):  # we have encountered an AmbiguousAirway
                for airway in airway_names.possibilities:
                    for waypoint in airway.waypoints:
                        if waypoint.identifier in self._points_in_space_dict:
                            if isinstance(self._points_in_space_dict[waypoint.identifier], nav_objects.AmbiguousPoint):
                                # trying to match with an AmbiguousElement in the points_in_space_dict, need a loop
                                for point in self._points_in_space_dict[waypoint.identifier].possibilities:
                                    if point.coordinates == waypoint.coordinates:
                                        if airway.identifier not in point.available_airways:
                                            point.add_available_airway(airway.identifier)
                            else:
                                # trying to match with a single item
                                if self._points_in_space_dict[waypoint.identifier].coordinates == \
                                        waypoint.coordinates:
                                    # need to check if it's there first!
                                    if airway.identifier not in \
                                            self._points_in_space_dict[waypoint.identifier].available_airways:
                                        self._points_in_space_dict[waypoint.identifier].add_available_airway(
                                            airway.identifier)
            else:  # we have encountered an Airway by itself
                for waypoint in airway_names.waypoints:
                    if waypoint.identifier in self._points_in_space_dict:
                        if isinstance(self._points_in_space_dict[waypoint.identifier], nav_objects.AmbiguousPoint):
                            # trying to match with an AmbiguousElement in the points_in_space_dict, need a loop
                            for point in self._points_in_space_dict[waypoint.identifier].possibilities:
                                if point.coordinates == waypoint.coordinates:
                                    if airway_names.identifier not in point.available_airways:
                                        point.add_available_airway(airway_names.identifier)
                        else:
                            # trying to match with a single item
                            if self._points_in_space_dict[waypoint.identifier].coordinates == \
                                    waypoint.coordinates:
                                # need to check if it's there first!
                                if airway_names.identifier not in \
                                        self._points_in_space_dict[waypoint.identifier].available_airways:
                                    self._points_in_space_dict[waypoint.identifier].add_available_airway(
                                        airway_names.identifier)

    def combined_dict_creator(self):
        """
        new function to create a dictionary with dictionary entry objects
        """
        combined_dict_new = {}

        for key, val in self._airport_dict.items():
            combined_dict_new[key] = nav_objects.NavDictEntry(key, airports=val)
        
        for key, val in self._points_in_space_dict.items():
            if key in combined_dict_new:
                combined_dict_new[key].add_points_in_space(val)
            else:
                combined_dict_new[key] = nav_objects.NavDictEntry(key, points_in_space=val)
                
        for key, val in self._airway_dict.items():
            if key in combined_dict_new:
                combined_dict_new[key].add_airways(val)
            else:
                combined_dict_new[key] = nav_objects.NavDictEntry(key, airways=val)
        return combined_dict_new

    @property
    def cycle(self):
        return self._cycle

    @property
    def airports(self):
        return self._airport_dict
    
    @property
    def navaids(self):
        return self._navaid_dict
    
    @property
    def waypoints(self):
        return self._waypoint_dict
    
    @property
    def airways(self):
        return self._airway_dict
    
    @property
    def points_in_space(self):
        return self._points_in_space_dict
    
    @property
    def combined_dict_entries(self):
        return self._combined_dict
