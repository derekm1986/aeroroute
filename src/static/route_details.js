// Lists every point of the selected route under the map, with how it is reached and how far it is

function showDetails(points) {
  const details = document.getElementById('details');
  const distance = value => value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const rows = points.map((point, i) => {
    const row = document.createElement('tr');
    row.className = point.type;
    const cells = [
      [i + 1, 'number'],
      [point.name, 'code name'],
      [point.type === 'passed' ? 'along airway' : point.type, ''],
      [point.via, 'code'],
      [point.latitude.toFixed(6), 'number'],
      [point.longitude.toFixed(6), 'number'],
      [i ? distance(point.leg) : '', 'number'],
      [distance(point.total), 'number'],
    ];
    for (const [text, className] of cells) {
      const cell = row.insertCell();
      cell.textContent = text;
      cell.className = className;
    }
    return row;
  });
  details.querySelector('tbody').replaceChildren(...rows);
  details.querySelector('.scroll').scrollTop = 0;
}
