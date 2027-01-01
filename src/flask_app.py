from flask import Flask, render_template, request
from aeroroute import aeroroute_input
from cdr_handler import cdr_finder_dep_arr
from route_map import map_points
from route_splicer import DEFAULT_MIN_DISTANCE, LOWEST_MIN_DISTANCE, splice_routes

app = Flask(__name__)

@app.route('/distance', methods=['GET', 'POST'])
def distancefinder():
    
    route = result = None
    points = []
    
    if request.method == 'POST':
        route = request.form.get('route').upper()
        result = aeroroute_input(route)
        points = map_points(route)
    
    return render_template('distance.html', route=route, result=result, points=points)

@app.route('/cdr', methods=['GET', 'POST'])
def cdr():
    
    result = None
    departure = str()
    arrival = str()
    routes = []

    if request.method == 'POST':
        result = None
        departure = request.form.get('departure').upper()
        arrival = request.form.get('arrival').upper()
        result = cdr_finder_dep_arr(departure, arrival)
        routes = [map_points(item.route_string) for item in result]
    
    return render_template('cdr.html', departure=departure, arrival=arrival, result=result, routes=routes)

@app.route('/routesplicer', methods=['GET', 'POST'])
def routesplicer():

    result = None
    departure = str()
    arrival = str()
    contains = str()
    does_not_contain = str()
    min_from_departure = min_from_arrival = DEFAULT_MIN_DISTANCE
    cdrs = []
    routes = []

    if request.method == 'POST':
        departure = request.form.get('departure').upper().strip()
        arrival = request.form.get('arrival').upper().strip()
        contains = request.form.get('contains', '').upper()
        does_not_contain = request.form.get('does_not_contain', '').upper()
        min_from_departure = request.form.get('min_from_departure', DEFAULT_MIN_DISTANCE, type=int)
        min_from_arrival = request.form.get('min_from_arrival', DEFAULT_MIN_DISTANCE, type=int)
        min_from_departure = max(min_from_departure, LOWEST_MIN_DISTANCE)
        min_from_arrival = max(min_from_arrival, LOWEST_MIN_DISTANCE)
        cdrs = [item for item in cdr_finder_dep_arr(departure, arrival)
                if item.dep_airport == departure and item.arr_airport == arrival]
        result = splice_routes(departure, arrival, min_from_departure, min_from_arrival)
        routes = [map_points(item.route_string) for item in cdrs] + [item.points for item in result]

    return render_template('routesplicer.html', departure=departure, arrival=arrival, contains=contains,
                           does_not_contain=does_not_contain, min_from_departure=min_from_departure,
                           min_from_arrival=min_from_arrival, lowest_min_distance=LOWEST_MIN_DISTANCE,
                           default_min_distance=DEFAULT_MIN_DISTANCE, cdrs=cdrs, result=result, routes=routes)

if __name__ == '__main__':
    app.run(debug=False)
