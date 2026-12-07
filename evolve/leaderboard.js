const $ = id => document.getElementById(id),
  fmt = n => Number(n).toLocaleString();
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
async function load(name) {
  const response = await fetch('evolve/generated/' + name, { cache: 'no-cache' });
  if (!response.ok) throw new Error(name);
  return response.json();
}
function stat(value, label) {
  const span = el('span');
  span.append(el('strong', fmt(value)), label);
  return span;
}
async function board() {
  const [{ contributors, totals }, map] = await Promise.all([
    load('contributors.json'),
    load('evolution-starters.json').catch(() => null),
  ]);
  // The map total is the same number the home page shows: accepted contributions plus model predictions.
  $('board-stats').replaceChildren(
    stat(contributors.length, 'contributors'),
    stat(totals.contributions, 'accepted contributions'),
    stat(map ? map.edges : totals.connections, 'connections on the map'),
    stat(totals.awaiting_review, 'awaiting review'),
  );
  $('board-rows').replaceChildren(
    ...contributors.map((person, index) => {
      const row = el('tr');
      row.append(
        el('td', String(index + 1)),
        el('td', person.name),
        ...['contributions', 'connections', 'awaiting_review', 'clusters'].map(key => el('td', fmt(person[key]))),
      );
      return row;
    }),
  );
}
board().catch(() => ($('board-stats').textContent = 'The leaderboard could not be loaded.'));
