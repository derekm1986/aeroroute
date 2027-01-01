// Draws a route on a map, using the points that route_map.py lists
// world.json has the coastlines, borders and large lakes, from naturalearthdata.com (public domain)

const WORLD_STYLES = {
  land: { color: '#a9b4be', weight: 1, fillColor: '#fff', fillOpacity: 1 },
  states: { color: '#d3dae0', weight: 1, fill: false },
  water: { color: '#a9b4be', weight: 1, fillColor: '#dfe9f1', fillOpacity: 1 },
};

// lists points along the shortest path between two places, which is a curve on the map
function curve(from, to) {
  const rad = Math.PI / 180;
  const vector = ([lat, lon]) => [Math.cos(lat * rad) * Math.cos(lon * rad), Math.cos(lat * rad) * Math.sin(lon * rad), Math.sin(lat * rad)];
  const a = vector(from), b = vector(to);
  const angle = Math.acos(Math.min(1, Math.max(-1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])));
  const steps = Math.max(1, Math.ceil(angle / rad));
  const line = [from];
  for (let i = 1; i < steps; i++) {
    const p = Math.sin(angle * (1 - i / steps)), q = Math.sin(angle * i / steps);
    const [x, y, z] = a.map((value, n) => p * value + q * b[n]);
    line.push([Math.atan2(z, Math.hypot(x, y)) / rad, Math.atan2(y, x) / rad]);
  }
  line.push(to);
  return line;
}

// keeps a line in one piece when it crosses the 180 degree longitude line
function unwrap(line) {
  let last = line[0][1];
  return line.map(([lat, lon]) => {
    last = lon + 360 * Math.round((last - lon) / 360);
    return [lat, last];
  });
}

// places to try for a label, each is which side of the dot it goes on and how far away it is
function labelPlaces(distance) {
  const d = distance, near = distance * 0.7;
  return [
    ['right', d, 0], ['left', -d, 0], ['top', 0, -d], ['bottom', 0, d],
    ['right', near, -near], ['right', near, near], ['left', -near, -near], ['left', -near, near],
  ];
}

// moves labels so they don't cover each other or the dots
// airports and points that were typed always get a label, further away with a thin line if it is crowded
// points passed along an airway are hidden if they don't fit, until the map is zoomed in
function placeLabels(map, markers, leaders) {
  leaders.clearLayers();
  const edge = map.getContainer().getBoundingClientRect();
  const controls = [...map.getContainer().querySelectorAll('.leaflet-control')];
  const taken = [...markers.map(marker => marker.getElement()), ...controls].map(element => element.getBoundingClientRect());
  const overlaps = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;

  for (const marker of markers) {
    const label = marker.getTooltip();
    const element = label.getElement();
    const passed = element.classList.contains('passed');
    const inView = map.getBounds().contains(marker.getLatLng());
    const fits = (passed || !inView ? [9] : [9, 22, 36, 52, 70, 90, 115, 145]).some(distance =>
      labelPlaces(distance).some(([direction, x, y]) => {
        label.options.direction = direction;
        label.options.offset = [x, y];
        label.update();
        const box = element.getBoundingClientRect();
        const inside = box.left >= edge.left && box.right <= edge.right && box.top >= edge.top && box.bottom <= edge.bottom;
        if ((inView && !inside) || taken.some(other => overlaps(box, other))) return false;
        taken.push(box);
        if (distance > 22) {
          const dot = map.latLngToContainerPoint(marker.getLatLng());
          L.polyline([marker.getLatLng(), map.containerPointToLatLng(dot.add([x, y]))],
            { color: '#17324d', weight: 1, interactive: false }).addTo(leaders).bringToBack();
        }
        return true;
      }));
    element.style.visibility = fits || !passed ? '' : 'hidden';
  }
}

function createRouteMap(element, worldUrl) {
  const map = L.map(element, { zoomSnap: 0.25, zoomAnimation: false, fadeAnimation: false, minZoom: 2, maxZoom: 11 });
  map.createPane('world').style.zIndex = 300;  // under the route
  const renderer = L.canvas({ pane: 'world', padding: 0.5 });
  fetch(worldUrl).then(response => response.json()).then(world => {
    for (const shift of [0, -360, 360]) {  // repeated on both sides, for routes that cross the Pacific
      L.geoJSON(world, {
        pane: 'world', renderer, interactive: false,
        style: feature => WORLD_STYLES[feature.properties.kind],
        coordsToLatLng: ([lon, lat]) => L.latLng(lat, lon + shift),
      }).addTo(map);
    }
  });
  const layer = L.featureGroup().addTo(map);
  const leaders = L.layerGroup().addTo(map);
  let markers = [];
  map.on('zoomend', () => placeLabels(map, markers, leaders));

  return function show(points) {
    showDetails(points);
    markers = [];
    layer.clearLayers();
    const places = unwrap(points.map(point => [point.latitude, point.longitude]));
    const line = places.slice(1).flatMap((place, i) => curve(places[i], place));
    const route = L.polyline(unwrap(line.length ? line : places), { color: '#c2185b', weight: 3 }).addTo(layer);
    map.fitBounds(route.getBounds(), { padding: [60, 40], maxZoom: 11, animate: false });

    const drawn = points.map((point, i) => {
      const passed = point.type === 'passed';
      const label = document.createElement('span');
      label.textContent = point.name;
      const marker = L.circleMarker(places[i], {
        radius: point.type === 'airport' ? 7 : passed ? 3 : 5,
        color: '#17324d', weight: 2, fillColor: point.type === 'airport' ? '#17324d' : '#fff', fillOpacity: 1,
      }).bindTooltip(label, { permanent: true, className: 'map-label ' + point.type }).addTo(layer);
      return { marker, rank: { airport: 0, point: 1 }[point.type] ?? 2 };
    });
    markers = drawn.sort((a, b) => a.rank - b.rank).map(item => item.marker);
    placeLabels(map, markers, leaders);
  };
}

// shows the route of the first table row on the map, and of any other row that is clicked
function showSelectedRow(routes, worldUrl) {
  const rows = document.querySelectorAll('tr[data-route]');
  if (!rows.length) return;
  const show = createRouteMap('map', worldUrl);
  const select = row => {
    rows.forEach(other => other.classList.toggle('shown', other === row));
    show(routes[row.dataset.route]);
  };
  rows.forEach(row => row.addEventListener('click', () => select(row)));
  select(rows[0]);
}
