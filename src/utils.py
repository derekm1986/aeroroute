import logging
import re
import nav_objects
import copy
from vincenty import vincenty_indirect


def list_parser(input_list, nav_library) -> nav_objects.Route | str:
    """
    this will work with the new combined dictionary and contains logic to handle dictionary entries
    that contain different types of nav data objects
    :return: Route object, or an error message if anything was not found
    """
    output = nav_objects.Route()

    for item in input_list:

        if "/" in item:  # manual input detected
            found_item = manual_waypoint_maker(item)
        
        else:
            if item in nav_library.combined_dict_entries:
                found_item = copy.deepcopy(nav_library.combined_dict_entries[item])  # deepcopy is necessary so I won't modify original
            else:
                found_item = None

        if found_item is None:  # nothing found in combined_dict!
            found_item = item

        output.add_element(found_item)

    multiple_types = False

    for item in output.elements:
        if isinstance(item, nav_objects.NavDictEntry):
            if item.single_entry:
                output.replace_element(output.elements.index(item), item.get_single)
            else:  # multiple types found
                multiple_types = True

    if multiple_types:
        output = multiple_types_resolver(output)

    # is there a None in the route?  Could this be a SID or STAR?
    for index, item in enumerate(output.elements):
         if isinstance(item, str):
            previous_item = output.elements[index - 1] if index > 0 else None
            next_item = (
                output.elements[index + 1]
                if index < output.num_elements - 1
                else None
            )

            if isinstance(previous_item, nav_objects.Airport) and isinstance(next_item, (nav_objects.PointInSpace, 
                                                                                     nav_objects.AmbiguousPoint)):
                if terminal_procedure_recognizer(item):
                    output.replace_element(index, 
                                           nav_objects.TerminalProcedure(item, "SID", previous_item.identifier))
    
            elif isinstance(next_item, nav_objects.Airport) and isinstance(previous_item, (nav_objects.PointInSpace, 
                                                                                       nav_objects.AmbiguousPoint)):
                if terminal_procedure_recognizer(item):
                    output.replace_element(index, 
                                           nav_objects.TerminalProcedure(item, "STAR", next_item.identifier))

    # still a string in the route? then return an error message
    # re-write to look for valid objects instead
    not_found = [item for item in output.elements if isinstance(item, str)]

    if not_found:
        return ", ".join(not_found) + " not found."

    return output
    
def pair_maker(input_waypoints):
    """
    generator function that makes pairs of Coordinates
    :param input_waypoints: Route or a list of elements
    :return: tuple of two Coordinates objects
    """
    
    # below is so that the function will accept a list of elements as well
    if type(input_waypoints) is nav_objects.Route:
        route_before_airways = input_waypoints.elements
    else:
        route_before_airways = input_waypoints

    route = []
    
    # looking for airways
    for item in route_before_airways:
        if isinstance(item, nav_objects.AirwayInRoute):
            for waypoint in item.waypoints:
                route.append(waypoint)
        elif isinstance(item, nav_objects.TerminalProcedure):
            pass
        else:
            route.append(item)

    pairs = []
    
    i = 0

    while i <= (len(route) - 2):  # make pairs of each waypoint and the waypoint after it
        pair = [route[i].coordinates, route[i + 1].coordinates]
        i += 1
        pairs.append(pair)
    
    return pairs


def distance_summer(input_coordinates) -> float:
    """
    calculates the sum of distances between a list of coordinates
    :param input_coordinates: list of Coordinates objects
    :return: sum of distances in nautical miles
    """

    sum_distance = 0.00  # establish sum_distance and put zero in it
  
    for pair in pair_maker(input_coordinates):
        result = vincenty_indirect(pair)

        if isinstance(result, tuple):
            pair_distance = result[0]
        else:
            pair_distance = result

        sum_distance += pair_distance

    return sum_distance

def possible_airways(item) -> list[nav_objects.Airway]:
    """
    lists every airway that a route element could be
    """
    if isinstance(item, nav_objects.NavDictEntry):
        item = item.airways
    if isinstance(item, nav_objects.AmbiguousAirway):
        return item.possibilities
    return [item] if isinstance(item, nav_objects.Airway) else []


def possible_points(item) -> list[nav_objects.PointInSpace]:
    """
    lists every point in space that a route element could be
    """
    if isinstance(item, nav_objects.NavDictEntry):
        item = item.points_in_space
    if isinstance(item, nav_objects.AmbiguousPoint):
        return item.possibilities
    return [item] if isinstance(item, nav_objects.PointInSpace) else []


def is_on_airway(point: nav_objects.PointInSpace, airway: nav_objects.Airway) -> bool:
    """
    checks if a point is on an airway, by name and coordinates
    """
    return any(waypoint.identifier == point.identifier and waypoint.coordinates == point.coordinates
               for waypoint in airway.waypoints)


def touches_airway(input_route: nav_objects.Route, index: int) -> bool:
    """
    checks if a point on either side is on an airway that the element at index could be
    :param input_route: Route object
    :param index: position of the possible airway in the route, not the first or last element
    :return: True if at least one side is on the airway
    """
    neighbors = (possible_points(input_route.get_element(index - 1)) +
                 possible_points(input_route.get_element(index + 1)))

    return any(is_on_airway(point, airway)
               for airway in possible_airways(input_route.get_element(index))
               for point in neighbors)


def find_connections(input_route: nav_objects.Route, index: int) -> list[tuple]:
    """
    finds every way that the element at index could be an airway joining the elements on both sides of it
    :param input_route: Route object
    :param index: position of the possible airway in the route, not the first or last element
    :return: list of (previous point, airway, next point)
    """
    connections = []

    for airway in possible_airways(input_route.get_element(index)):
        previous_points = [p for p in possible_points(input_route.get_element(index - 1)) if is_on_airway(p, airway)]
        next_points = [p for p in possible_points(input_route.get_element(index + 1)) if is_on_airway(p, airway)]
        connections += [(p, airway, n) for p in previous_points for n in next_points]

    return connections


def connect_airways(input_route: nav_objects.Route) -> nav_objects.Route:
    """
    settles airways and the points on both sides of them together, using the connection between them
    leaves them alone if there is no connection, or if there are connections to different places
    :param input_route: Route object
    :return: Route object with connected airways and points deambiguated
    """
    changed = True

    while changed:  # settling one airway can settle a point for the airway next to it
        changed = False

        for index in range(1, input_route.num_elements - 1):
            around = input_route.elements[index - 1:index + 2]
            if [type(item) for item in around] == [nav_objects.PointInSpace, nav_objects.Airway,
                                                   nav_objects.PointInSpace]:
                continue  # already settled

            connections = find_connections(input_route, index)

            if connections and all(previous_point.coordinates == connections[0][0].coordinates and
                                   next_point.coordinates == connections[0][2].coordinates
                                   for previous_point, _, next_point in connections):
                for offset, item in enumerate(connections[0]):
                    input_route.replace_element(index - 1 + offset, item)
                changed = True

    return input_route


def multiple_types_resolver(input_route: nav_objects.Route) -> nav_objects.Route:
    """
    logic for multiple types lives here, work in progress
    """
    #  print("multiple_types_resolver was called")
    
    # no airways in first or last positions, if airway present, remove item from list
    if isinstance(input_route.first_element, nav_objects.NavDictEntry) or isinstance(input_route.last_element, 
                                                                                     nav_objects.NavDictEntry):
        input_route = multiple_types_beginning_end_airway(input_route)

    # airports cannot be intermediate route elements
    for index in range(1, input_route.num_elements - 1):
        item = input_route.get_element(index)
        if isinstance(item, nav_objects.NavDictEntry):
            item.remove_airports()

    input_route = multiples_cleanup(input_route)

    input_route = connect_airways(input_route)

    # could still be a point or an airway? if either side is on the airway, then the airway was meant
    # the route is refused later if the other side doesn't connect
    for index in range(1, input_route.num_elements - 1):
        item = input_route.get_element(index)
        if isinstance(item, nav_objects.NavDictEntry) and not item.single_entry:
            if touches_airway(input_route, index):
                item.remove_points_in_space()
            else:
                item.remove_airways()

    # no airway to airway

    # favor airports over points in space in first or last positions

    if input_route.num_elements > 2:
        # airways are possible with this length of route
        print("airways are possible!")

        # am I touching an airway?  must be a point in space!

        # am I touching an airport?  can't be an airway!
    
    for item in input_route.elements:
        if isinstance(item, nav_objects.NavDictEntry):
            #  print("Multiple items found in following entry: ", item)
            input_route.replace_element(input_route.elements.index(item), item.get_single)  # remove this once logic is in place

    return input_route


def multiple_type_checker(input_route: nav_objects.Route) -> bool:
    """
    checks for multiple types in a Route object
    :param input_route: Route object
    :return: True if multiple types found, False if not
    """
    for item in input_route.elements:
        if not item.single_entry:
            return True
    return False

def multiples_cleanup(input_route: nav_objects.Route) -> nav_objects.Route:
    """
    cleans up multiple types in a Route object
    :param input_route: Route object
    :return: Route object with multiple types cleaned up
    """
    for item in input_route.elements:
        if isinstance(item, nav_objects.NavDictEntry):
            if item.single_entry:  # only one item in list, deambiguate to that item
                input_route.replace_element(input_route.elements.index(item), item.get_single)
    return input_route

def multiple_types_beginning_end_airway(input_route: nav_objects.Route) -> nav_objects.Route:

    if isinstance(input_route.first_element, nav_objects.NavDictEntry):
        new_item = input_route.get_element(0)
        new_item.remove_airways()
        input_route.replace_element(0, new_item)

    if isinstance(input_route.last_element, nav_objects.NavDictEntry):
        new_item = input_route.get_element(-1)
        new_item.remove_airways()
        input_route.replace_element(-1, new_item)

    return input_route

def multiple_point_finder(input_waypoints: nav_objects.Route) -> list[list[int]]:
    """
    helper function for deambiguator_brute
    :param input_waypoints: Route object
    :return: list of lists of integers representing positions of multiple points in the route   
    """
    # finding ambiguous waypoint positions and grouping them together into a "matrix"

    found_multiples = [i for i, x in enumerate(input_waypoints.elements) if type(x) is nav_objects.AmbiguousPoint]

    multiples_map = []

    last_waypoint = -9  # have to fill it with something

    # this groups ambiguous elements together if they are sequential
    for waypoint in found_multiples:  # detect if elements are next to each other
        if waypoint == last_waypoint + 1:  # waypoint is sequential to waypoint before it
            multiples_map[len(multiples_map) - 1].append(waypoint)  # group with previous waypoint
        else:  # waypoint stands alone
            multiples_map.append([waypoint])
        last_waypoint = waypoint

    return multiples_map


def deambiguator_brute(input_route: nav_objects.Route, multiplesmatrix) -> nav_objects.Route:
    """
    deambiguates points in a route using a brute force method
    :param input_route: Route object
    :param multiplesmatrix: list of lists of integers representing positions of multiple points in the route
    :return: Route object with points deambiguated
    """
    
    for multipleset in multiplesmatrix:

        allareambiguous = False
        firstisambiguous = False
        lastisambiguous = False

        possibilitieslist = []
        multiplesetelements = []
        
        if len(multipleset) == input_route.num_elements:
            allareambiguous = True
            firstisambiguous = True
            lastisambiguous = True

        elif 0 in multipleset:
            firstisambiguous = True
        
        # should below statement be an elif?
        elif input_route.num_elements - 1 in multipleset:
            lastisambiguous = True

        for listposition in multipleset:
            multiplesetelements.append(nav_objects.TBWrapper(input_route.get_element(listposition),
                                                         listposition, True))

        # single ambiguous point between a SID and STAR
        between_procedures = (
            input_route.num_elements == 5
            and multipleset == [2]
            and isinstance(input_route.get_element(0), nav_objects.Airport)
            and isinstance(input_route.get_element(1), nav_objects.TerminalProcedure)
            and isinstance(input_route.get_element(3), nav_objects.TerminalProcedure)
            and isinstance(input_route.get_element(4), nav_objects.Airport)
        )

        if allareambiguous is False and firstisambiguous is False:
            # add previous waypoint to beginning of multiplesetelements
            previous_index = 0 if between_procedures else multipleset[0] - 1
            previous_element = input_route.get_element(previous_index)

            if not isinstance(previous_element, (nav_objects.Airway, nav_objects.AmbiguousAirway, 
                                                 nav_objects.AirwayInRoute, nav_objects.TerminalProcedure)):

                multiplesetelements.insert(0, nav_objects.TBWrapper(previous_element, previous_index))      
        
        if allareambiguous is False and lastisambiguous is False:
            # add next waypoint to end of multiplesetelements 
            next_index = 4 if between_procedures else multipleset[-1] + 1
            next_element = input_route.get_element(next_index)

            if not isinstance(next_element, (nav_objects.Airway, nav_objects.AmbiguousAirway, 
                                             nav_objects.AirwayInRoute, nav_objects.TerminalProcedure)):

                multiplesetelements.append(nav_objects.TBWrapper(next_element, next_index))
        
        elementposition = 0

        for element in multiplesetelements:
            if elementposition == 0:  # first in the list, no copying needed here
                if element.was_ambiguous is False: # single element present
                    possibilitieslist.append([element])
                else:  # the element is ambiguous
                    ambiguousid = 0
                    for possibility in element.waypoint.possibilities:
                        possibilitieslist.append([nav_objects.TBWrapper(possibility, element.original_position, True,
                                                                    ambiguousid)])
                        ambiguousid += 1

            else:  # it's after first in the list

                if element.was_ambiguous is False:  # single element present
                    for item in possibilitieslist:
                        item.append(element)  # add to each list by one
                else:  # the element is ambiguous, complicated copy and append operation needed

                    returnedlist = []

                    for possibilityfromlist in possibilitieslist:
                        ambiguousid = 0
                        for possibilityfromelement in element.waypoint.possibilities:
                            returnedlist.append(possibilityfromlist + [nav_objects.TBWrapper(possibilityfromelement,
                                                                                         element.original_position
                                                                                         , True, ambiguousid)])
                            ambiguousid += 1

                    possibilitieslist = returnedlist

            elementposition += 1

        logging.info("There are " + str(len(possibilitieslist)) + " possibilities to compute.")

        leaderboard = []

        for possibility in possibilitieslist:  # compute distances
            leaderboard.append([distance_summer(possibility), possibility])

        shortestdistance = float('Inf')  # fill with worst-case scenario so anything else is smaller

        for competitor in leaderboard:  # establish which is shortest
            if competitor[0] < shortestdistance:
                shortestdistance = competitor[0]
                shortestcompetitor = competitor

        for point in shortestcompetitor[1]:  # deambiguate using shortestcompetitor
            if point.was_ambiguous is True:
                input_route.deambiguate(point.original_position, point.ambiguous_id)

    return input_route


def choose_point_on_airway(input_route: nav_objects.Route, point_index: int, airway_index: int) -> None:
    """
    picks the possibility of an ambiguous point that is on the airway
    does nothing if there isn't one, or if there are several in different places
    :param input_route: Route object
    :param point_index: position of the AmbiguousPoint in the route
    :param airway_index: position of the airway in the route
    :return: None
    """
    airway_name = input_route.get_element(airway_index).identifier
    possibilities = input_route.get_element(point_index).possibilities
    matches = [index for index, possibility in enumerate(possibilities)
               if airway_name in possibility.available_airways]

    # an NDB and DME can be listed separately at the same spot, either one is fine
    # but don't guess between different places
    if matches and all(possibilities[index].coordinates == possibilities[matches[0]].coordinates
                       for index in matches):
        input_route.deambiguate(point_index, matches[0])


def deambiguate_points_using_airways(input_route: nav_objects.Route) -> nav_objects.Route:
    """
    use adjacent airways to solve ambiguous points
    :param input_route: Route object
    :return: Route object with points deambiguated using airways
    """
    airway_types = (nav_objects.Airway, nav_objects.AmbiguousAirway)
    last_index = input_route.num_elements - 1

    for index, item in enumerate(input_route.elements):
        if isinstance(item, nav_objects.AmbiguousPoint):
            if index > 0 and isinstance(input_route.get_element(index - 1), airway_types):
                # airway is before the point
                choose_point_on_airway(input_route, index, index - 1)
            elif index < last_index and isinstance(input_route.get_element(index + 1), airway_types):
                # airway is after the point
                choose_point_on_airway(input_route, index, index + 1)

    return input_route


def deambiguate_airways_using_points(input_route: nav_objects.Route) -> nav_objects.Route:
    """

    how can I make this fail in a better way?

    need some protection if deambiguate_points_using_airways doesn't work
    will try to get coordinates from an ambiguous element and fail

    use adjacent waypoints to solve ambiguous airways
    :param input_route: Route object
    :return: Route object with airways deambiguated using waypoints
    """
    
    for item in input_route.elements:
        
        match_flag = False

        if isinstance(item, nav_objects.AmbiguousAirway):
            
            current_index = input_route.elements.index(item)
            previous_index = input_route.elements.index(item) - 1
            next_index = input_route.elements.index(item) + 1
            
            # try to fail if previous is ambiguous point
            if isinstance(input_route.elements[previous_index], nav_objects.AmbiguousPoint):
                print("Previous element is ambiguous point. Cannot continue.")
                return input_route
            previous_item = input_route.elements[previous_index]
            
            # try to fail if next is ambiguous point
            if isinstance(input_route.elements[next_index], nav_objects.AmbiguousPoint):
                print("Next element is ambiguous point. Cannot continue.")
                return input_route
            next_item = input_route.elements[next_index]
            
            for airway in item.possibilities:
                match_flag = False
                for waypoint in airway.waypoints:
                    if all([waypoint.identifier == previous_item.identifier,
                           waypoint.coordinates == previous_item.coordinates]):
                        for second_waypoint in airway.waypoints:
                            if all([second_waypoint.identifier == next_item.identifier, 
                                   second_waypoint.coordinates == next_item.coordinates]):
                                input_route.deambiguate(current_index, item.possibilities.index(airway))
                                match_flag = True
                            if match_flag:
                                break
                    if match_flag:
                        break
                if match_flag:
                    break
            if not match_flag:
                print("Unable to deambiguate airway", item.identifier)
                # raise ValueError("Unable to deambiguate airway(s). Cannot continue.")
    
    return input_route


def slice_airways(input_route: nav_objects.Route) -> nav_objects.Route | None:
    """
    slices airways into only the waypoints you want
    :param input_route: Route object
    :return: Route object with airways sliced
    """
    
    for item in input_route.elements:
        if isinstance(item, (nav_objects.Airway)):
            current_index = input_route.elements.index(item)
            previous_index = input_route.elements.index(item) - 1
            next_index = input_route.elements.index(item) + 1
            previous_item = input_route.elements[previous_index]
            next_item = input_route.elements[next_index]

            full_airway_waypoints = []

            for waypoint in item.waypoints:
                full_airway_waypoints.append(waypoint.identifier)

            if (isinstance(previous_item, nav_objects.AmbiguousPoint) or
                    isinstance(next_item, nav_objects.AmbiguousPoint) or
                    previous_item.identifier not in full_airway_waypoints or
                    next_item.identifier not in full_airway_waypoints):
                print("Unable to connect airway(s).  Cannot continue.")
                return None

            start_position = None  # where is previous position in item.waypoints?
            end_position = None  # where is next position in item.waypoints?

            for waypoint in item.waypoints:
                if waypoint.identifier == previous_item.identifier and waypoint.coordinates == previous_item.coordinates:
                    start_position = item.waypoints.index(waypoint)
                if waypoint.identifier == next_item.identifier and waypoint.coordinates == next_item.coordinates:
                    end_position = item.waypoints.index(waypoint)

            if start_position is None or end_position is None:
                print("Unable to connect airway(s).  Cannot continue.")
                return

            # are we in the right order or do we need to reverse?
            if start_position > end_position:
                item.reverse_waypoints()
                last_position = len(item.waypoints) - 1
                start_position = last_position - start_position
                end_position = last_position - end_position

            input_route.replace_element(current_index, item.get_segment(start_position + 1, end_position))

    return input_route


def degrees_minutes_to_decimal(degrees: str, minutes: str, hemisphere: str) -> str:
    """
    converts degrees and minutes to decimal degrees, S and W are negative
    :param degrees: whole degrees
    :param minutes: whole minutes
    :param hemisphere: N, S, E or W
    :return: decimal degrees as a string, which is how Coordinates stores them
    """
    decimal = int(degrees) + int(minutes) / 60
    if hemisphere in "SW":
        decimal = -decimal
    return str(decimal)


def manual_waypoint_maker(input_string: str) -> nav_objects.PointInSpace | None:
    """
    turns user-inputted lat/long into usable manual waypoint
    :param input_string: user input lat/long coordinates
    :return: manual waypoint object or None
    """

    # also need to allow for 234234N/234234W format
    number = r"([+-]?(?:\d+\.?\d*|\.\d+))"
    decimal = re.fullmatch(number + "/" + number, input_string)
    degrees_minutes = re.fullmatch(r"(\d{2})([0-5]\d)([NS])/(\d{3})([0-5]\d)([EW])", input_string)

    if decimal:  # decimal format entered, 20.000000/-123.000000
        latitude, longitude = decimal.groups()
    elif degrees_minutes:  # degrees/minutes format entered, 5029N/05120W
        parts = degrees_minutes.groups()
        latitude = degrees_minutes_to_decimal(*parts[:3])
        longitude = degrees_minutes_to_decimal(*parts[3:])
    else:  # bad coordinates entered
        return None

    try:
        coordinates = nav_objects.Coordinates(latitude, longitude)
    except TypeError:  # latitude or longitude out of range
        return None

    return nav_objects.PointInSpace(input_string, coordinates, 'manual waypoint')


def terminal_procedure_recognizer(input_string: str) -> bool:
    """
    checks if input string is a terminal procedure using regular expressions
    :param input_string: user input string
    :return: True if input string is a terminal procedure, False if not
    """
    
    # do we start with 3-5 letters, have one number, and may end with a letter?
    pattern = r"^[A-Z]{3,5}\d[A-Z]?$"

    return bool(re.match(pattern, input_string))
