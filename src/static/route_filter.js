// Hides the table rows that don't match the "contains" and "does not contain" boxes, while typing

function filterRoutes(routes) {
  const view = document.getElementById('route-view');
  const boxes = ['contains', 'does_not_contain'].map(id => document.getElementById(id));
  const message = document.getElementById('no-matches');

  // everything in the written route, and every point it passes along an airway
  const rows = [...document.querySelectorAll('tr.route')].map(element => ({
    element,
    names: new Set([
      ...element.querySelector('.route-string').textContent.trim().split(/\s+/),
      ...(routes[element.dataset.route] || []).map(point => point.name),
    ]),
  }));

  const apply = () => {
    const [required, banned] = boxes.map(box => box.value.toUpperCase().split(/[\s,]+/).filter(Boolean));
    for (const { element, names } of rows) {
      element.hidden = !required.every(name => names.has(name)) || banned.some(name => names.has(name));
    }

    for (const section of document.querySelectorAll('section.routes')) {
      const all = section.querySelectorAll('tr.route').length;
      const left = section.querySelectorAll('tr.route:not([hidden])').length;
      section.querySelector('.count').textContent = left === all ? ` (${all})`
        : `: ${left} ${left === 1 ? 'matches' : 'match'} your filters, ${all - left} hidden`;
      section.querySelector('table').hidden = left === 0;
    }

    // keep the map and details on a route that is still listed
    const drawable = rows.map(row => row.element).filter(row => !row.hidden && row.dataset.route);
    message.hidden = rows.some(row => !row.element.hidden);
    if (view) {
      view.hidden = drawable.length === 0;
      if (drawable.length && !drawable.some(row => row.classList.contains('shown'))) drawable[0].click();
    }
  };

  boxes.forEach(box => box.addEventListener('input', apply));
  apply();
}
