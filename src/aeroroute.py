"""
A program I use to get the length of routes typed in human-readable
format.  Requires AIRAC files in vasFMC format in a /AIRAC/ folder.
"""
import nav_data_library
import utils
import nav_objects
import logging
import math
from paths import PROJECT_FOLDER
from route_result import RouteItem, RouteResult

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s (%(levelname)s): %(message)s (Line: %(lineno)d [%(filename)s])",
    datefmt='%Y-%m-%d %I:%M:%S %p',
    filename=PROJECT_FOLDER / 'aeroroute.log',
    encoding='utf-8',
    filemode='w'
)

logging.info("Program starting")

NAV_DATA = nav_data_library.NavDataLibrary()

def main() -> None:
    """
    The main method of the program
    :return: nothing
    """
    print('\n***Aeroroute loading***')

    # create nav_data_library object
    # nav_data = nav_data_library.NavDataLibrary()

    while True:

        # allows user to input waypoint(s)/exit instructions to list
        print('\nType "quit" to exit program, enter 20.000000/-123.000000 or 5029N/05120W format for manual waypoints')
        input_string = input("Enter input string: ")
        print("")
        input_string = input_string.upper()
        
        logging.debug("Input string was: " + input_string)  # log inputted string

        if input_string == "QUIT":
            print('***Program exiting***')
            break

        if len(input_string) == 0:
            print("No input detected")
            continue

        print('Distance in nm:', aeroroute_input(input_string))
        

def compute_route(route_string: str, nav_data=NAV_DATA) -> RouteResult:
    """
    works out a route without anyone watching, always returns a RouteResult and never raises an error
    :param route_string: the route, such as "ABI J4 FUZ"
    :return: RouteResult with the distance and the route that was used, or the error
    """
    try:
        result = distance_and_route(route_string, nav_data)
    except Exception:
        logging.exception("Unexpected problem with route: " + str(route_string))
        result = RouteResult(ok=False, error="Unexpected problem, see the log.")

    if nav_data.cycle is not None:
        result.cycle = nav_data.cycle.identifier

    return result


def distance_and_route(route_string: str, nav_data) -> RouteResult:
    """
    does the work for compute_route, without the cycle and without catching unexpected problems
    """
    input_list = route_string.upper().split()

    if len(input_list) < 2:
        return RouteResult(ok=False, error="A route needs at least two items.")

    route = settle_route(input_list, nav_data)

    if isinstance(route, str):  # settle_route returned an error message
        return RouteResult(ok=False, error=route)

    distance = round(utils.distance_summer(route), 2)

    if math.isnan(distance):
        return RouteResult(ok=False, error="Unable to compute the distance.")

    return RouteResult(ok=True, distance=distance, route=[describe_element(item) for item in route])


def describe_element(item) -> RouteItem:
    """
    describes a settled route element for a RouteResult
    """
    if isinstance(item, nav_objects.AirwayInRoute):
        return RouteItem(item.identifier, "airway", points=[describe_element(point) for point in item.waypoints])

    if isinstance(item, nav_objects.TerminalProcedure):
        return RouteItem(item.identifier, item.type_element)

    return RouteItem(item.identifier, "airport" if isinstance(item, nav_objects.Airport) else "point",
                     float(item.coordinates.latitude), float(item.coordinates.longitude))


def aeroroute_input(input_string: str, nav_data=NAV_DATA):
    """
    looks up a single item, or gets the distance of a route
    :return: nav data entry for a single item, distance in nautical miles, or an error message
    """
    input_list = input_string.split()
    
    if len(input_list) == 1:  # single item, what happens if item doesn't exist? uses old nav_data_library method
        #  print('Single item detected, looking up item.')
        logging.debug("Looking up single item: " + input_list[0])
        if input_list[0] not in nav_data.combined_dict_entries:
            logging.info("Single item " + input_list[0] + " not found.")
            return input_list[0] + " not found."
        else:
            found_item = nav_data.combined_dict_entries[input_list[0]]
            logging.info("Single item " + input_list[0] + " is " + str(found_item))
            return found_item

    route = settle_route(input_list, nav_data)

    if isinstance(route, str):  # settle_route returned an error message
        return route

    return round(utils.distance_summer(route), 2)  # round to hundredths of a nm


def settle_route(input_list: list[str], nav_data) -> nav_objects.Route | str:
    """
    The main logic for Aeroroute, works out what every item in the route is
    :return: Route object with everything settled, or an error message
    """
    repeated_item = identical_adjacent_string_detector(input_list)
    if repeated_item:  # there were multiple identical adjacent items
        return f"Multiple adjacent input found with name {repeated_item} - unable to compute."

    # no multiple adjacent inputs, pass on to list_parser
    input_route_obj = utils.list_parser(input_list, nav_data)  # changed for testing new NavDictEntry dictionary

    if isinstance(input_route_obj, str):  # list_parser returned an error message
        logging.warning(input_route_obj + " Back to beginning of loop" + str(input_list))
        return input_route_obj

    # airports cannot be intermediate route elements
    for item in input_route_obj.elements[1:-1]:
        if isinstance(item, nav_objects.Airport):
            return "Airport cannot be an intermediate route element."

    if input_route_obj.contains_airway:  # is there an airway in the route?
        # is airway at beginning of route? - not OK
        if isinstance(input_route_obj.first_element, (nav_objects.Airway, nav_objects.AmbiguousAirway)):
            logging.warning("Route started with an airway, back to beginning of loop" + str(input_list) + str(input_route_obj.elements))
            return("Route cannot start with an airway")

        # is airway at end of route? - not OK
        if isinstance(input_route_obj.last_element, (nav_objects.Airway, nav_objects.AmbiguousAirway)):
            logging.warning("Route ended with an airway, back to beginning of loop" + str(input_list) + str(input_route_obj.elements))
            return("Route cannot end with an airway")

        # no airways should touch another airway
        if adjacent_airway_detector(input_route_obj):
            # airways touch other airways - not OK
            return "Adjacent airways found.  Unable to compute."

    if input_route_obj.contains_airway:  # settle airways and points that connect to each other
        input_route_obj = utils.connect_airways(input_route_obj)

    if input_route_obj.contains_ambiguous_airway:  # deambiguating was not sucessful.  unable to compute
        logging.warning("Unable to deambiguate airway(s).  Cannot continue." + str(input_list) + str(input_route_obj.elements))
        return("Unable to deambiguate airway(s).  Cannot continue.")

    if input_route_obj.contains_airway:  # we need to unpack the airway into only the waypoints we want
        input_route_obj = utils.slice_airways(input_route_obj)
        if input_route_obj is None:
            logging.warning("Unable to connect airway(s).  Cannot continue.")
            return "Unable to connect airway(s).  Cannot continue."

    if input_route_obj.contains_airway:  # did not connect airways to points
        logging.warning("Unable to connect airway(s).  Cannot continue." + str(input_list) + str(input_route_obj.elements))
        return("Unable to connect airway(s).  Cannot continue.")

    if input_route_obj.contains_ambiguous_point:  # adjacent airways didn't find everything, brute is needed

        logging.info("Ambiguous point(s) still detected. Using brute deambiguator.")
        multiples_map = utils.multiple_point_finder(input_route_obj)
        input_route_obj = utils.deambiguator_brute(input_route_obj, multiples_map)

    if input_route_obj.contains_ambiguous_point:  # brute deambiguator was not successful.  unable to compute
        logging.warning("Unable to deambiguate point(s).  Cannot continue." + str(input_list) + str(input_route_obj.elements))
        return("Unable to deambiguate point(s).  Cannot continue.")

    # print(input_route_obj.elements) # for debug

    return input_route_obj


def identical_adjacent_string_detector(input_list: list[str]) -> str | None:
    """
    detects if there are multiple adjacent identical strings
    :param input_list: list of strings
    :return: the repeated string if detected, None if not detected
    """
    for i in range(len(input_list) - 1):
        if input_list[i] == input_list[i + 1]:
            logging.warning("Multiple adjacent input found with name: " + input_list[i])
            return input_list[i]
    return None


def adjacent_airway_detector(input_route_obj: nav_objects.Route) -> bool:
    """
    detects if two Airways or AmbiguousAirways are touching
    :param input_route_obj: input Route object containing route elements
    :return: True if detected, False if not detected 
    """
    for i in range(input_route_obj.num_elements - 1):
        if isinstance(input_route_obj.get_element(i), (nav_objects.Airway, nav_objects.AmbiguousAirway)) and \
                      isinstance(input_route_obj.get_element(i+1), (nav_objects.Airway, nav_objects.AmbiguousAirway)):
            logging.warning("Adjacent airways were found: " + str(input_route_obj.get_element(i)) + " " +
                            str(input_route_obj.get_element(i+1)))
            return True
    return False


if __name__ == "__main__":
    main()
    