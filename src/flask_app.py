from flask import Flask, render_template, request
from aeroroute import aeroroute_input
from cdr_handler import cdr_finder_dep_arr
from route_map import map_points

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

if __name__ == '__main__':
    app.run(debug=False)
