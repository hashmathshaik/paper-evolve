import { readRecord } from './record-model.js?v=e222c32ec09a';
import { repositoryInfo } from './contribution-repository.js?v=e222c32ec09a';
import { evolutionHash } from './evolution-route.js?v=e222c32ec09a';
/** Shows a task pack, a submission or an accepted record as a page. Dropped files are read here and never sent anywhere. */
const $ = id => document.getElementById(id);
// Everything from a file goes in as text, never as HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function link(text, href, className) {
  const a = el('a', text, className);
  a.href = href;
  if (/^https:/i.test(href)) {
    a.target = '_blank';
    a.rel = 'noopener';
  }
  return a;
}
const METHOD = { manual: 'by hand', local_model: 'with a local model', assistant: 'with an AI assistant', api: 'through an API' };
const KIND = {
  accepted: 'ACCEPTED RECORD · ON THE MAP',
  submission: 'SUBMISSION · NOT YET ACCEPTED',
  pack: 'TASK PACK · PAIRS WAITING FOR A REVIEW',
};

function paperBox(label, p) {
  const box = el('div', undefined, 'record-paper');
  box.append(
    el('small', [label, p.year, p.venue].filter(Boolean).join(' · ')),
    el('strong', p.title || 'Title not in this file'),
  );
  if (p.url) {
    const links = el('span');
    links.append(link('Read paper ↗', p.url), link('See it on the map →', 'index.html' + evolutionHash({ u: p.url })));
    box.append(links);
  }
  return box;
}
function section(title, text) {
  const box = el('section');
  box.append(el('h4', title), el('p', text));
  return box;
}
function quoteBox(q) {
  const box = el('div', undefined, 'record-quote'),
    foot = el('small');
  foot.append((q.side === 'earlier' ? 'Earlier paper' : 'Later paper') + ' · ' + q.where);
  if (q.url) foot.append(' · ', link('Open the source ↗', q.url));
  if (q.found !== null)
    foot.append(
      ' · ',
      el('span', q.found ? '✓ quote is in the source text' : '✗ quote is not in the source text', q.found ? 'ok' : 'bad'),
    );
  box.append(el('blockquote', q.quote), foot);
  return box;
}
function cardBox(c) {
  const box = el('article', undefined, 'record-card'),
    head = el('div', undefined, 'record-tags');
  box.id = c.taskId;
  if (!c.decided) head.append(el('span', 'No decision yet', 'record-tag quiet'));
  else if (c.related)
    for (const r of c.relations)
      head.append(el('span', r.type + (Number.isFinite(r.confidence) ? ' · ' + r.confidence.toFixed(2) : ''), 'record-tag'));
  else head.append(el('span', 'Not connected', 'record-tag quiet'));
  if (c.decided && c.basis) head.append(el('small', 'Basis: ' + c.basis));
  const pair = el('div', undefined, 'record-pair');
  pair.append(paperBox('Earlier paper', c.earlier), el('div', '↓', 'record-arrow'), paperBox('Later paper', c.later));
  box.append(head, pair);
  if (c.reason) box.append(section(c.related ? 'Why they are connected' : 'Why not', c.reason));
  if (c.inherited) box.append(section('What was retained', c.inherited));
  if (c.changed) box.append(section('What changed', c.changed));
  if (c.evidence.length) {
    const evidence = el('section');
    evidence.append(el('h4', `Quoted evidence · ${c.evidence.length}`), ...c.evidence.map(quoteBox));
    box.append(evidence);
  }
  if (!c.decided)
    for (const [label, p] of [
      ['Earlier paper abstract', c.earlier],
      ['Later paper abstract', c.later],
    ])
      if (p.abstract) {
        const more = el('details');
        more.append(el('summary', label), el('p', p.abstract));
        box.append(more);
      }
  const prints = el('details', undefined, 'record-prints'),
    documents = [...new Set(c.evidence.map(q => q.document).filter(Boolean))];
  prints.append(
    el('summary', 'Fingerprints'),
    el('p', `Task ${c.taskId}\nTask SHA-256 ${c.taskSha}` + documents.map(d => `\nPDF SHA-256 ${d}`).join('')),
  );
  box.append(prints);
  return box;
}

function show(docs, origin) {
  const record = readRecord(docs),
    out = $('record');
  out.replaceChildren();
  if (!record) {
    out.append(
      el('p', 'This JSON is not a Paper Evolve task pack, submission or accepted record. Its contents are below.', 'record-problem'),
    );
  } else {
    const head = el('header', undefined, 'record-head'),
      facts = el('div', undefined, 'stats'),
      positive = record.cards.filter(c => c.related).length;
    head.append(el('div', KIND[record.kind], 'eyebrow'), el('h2', record.topic || record.packName || 'Paper pairs'));
    const fact = (value, label) => {
      const span = el('span');
      span.append(el('strong', String(value)), label);
      facts.append(span);
    };
    fact(record.cards.length, record.cards.length === 1 ? 'pair' : 'pairs');
    if (record.kind !== 'pack') fact(positive, positive === 1 ? 'connection' : 'connections');
    if (record.quotes.total) fact(`${record.quotes.found} of ${record.quotes.total}`, 'quotes found in their source text');
    head.append(facts);
    if (record.contributor)
      head.append(
        el(
          'p',
          `Contributed by ${record.contributor.name}, ${METHOD[record.contributor.method] || record.contributor.method} (${record.contributor.tool}).`,
        ),
      );
    if (record.review) {
      const by = record.review.kind === 'human' ? 'Reviewed by a human' : 'Checked by an AI assistant, not yet by a human',
        date = String(record.review.reviewed_at || '').slice(0, 10);
      head.append(el('p', `${by}: ${record.review.reviewer}${date ? ', ' + date : ''}.`), el('p', record.review.note, 'record-note'));
    }
    if (record.kind === 'submission')
      head.append(
        el(
          'p',
          record.hasPack
            ? 'This submission has not been accepted. A maintainer reads the sources before it reaches the map.'
            : 'Only the submission was given and its task pack is not published yet, so titles come from the quoted passages. Drop the task pack file together with it to see years, venues and abstracts.',
          'record-note',
        ),
      );
    if (record.undecided)
      head.append(el('p', `${record.undecided} other pair(s) in this pack have no decision in this file.`, 'record-note'));
    if (record.quotes.missing)
      head.append(
        el(
          'p',
          `${record.quotes.missing} quote(s) do not appear in the source text recorded in this file. The validator would reject it.`,
          'record-problem',
        ),
      );
    if (record.quotes.total)
      head.append(
        el(
          'p',
          'Each quote is compared with the passage text stored in the file. The source links open the paper so you can check the page yourself.',
          'small muted',
        ),
      );
    if (record.fingerprint) head.append(el('p', 'Submission SHA-256 ' + record.fingerprint, 'record-print'));
    if (origin) head.append(origin);
    out.append(head, ...record.cards.map(cardBox));
  }
  const raw = el('details', undefined, 'record-raw');
  raw.append(el('summary', 'The JSON itself'), ...docs.map(doc => el('pre', JSON.stringify(doc, null, 2))));
  out.append(raw);
  out.hidden = false;
  const wanted = new URLSearchParams(location.search).get('task'),
    target = (wanted && document.getElementById(wanted)) || out;
  if (target !== out) target.classList.add('wanted');
  target.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function problem(message) {
  $('record').replaceChildren(el('p', message, 'record-problem'));
  $('record').hidden = false;
}
async function showText(texts) {
  let docs;
  try {
    docs = texts.map(text => JSON.parse(text));
  } catch (error) {
    return problem('That is not valid JSON: ' + error.message);
  }
  // A submission names its task pack. If that pack is already published, fetch it for the years, venues and abstracts.
  const record = readRecord(docs);
  if (record?.kind === 'submission' && !record.hasPack && /^[a-z0-9-]+$/.test(record.packName)) {
    const pack = await fetch(`community/tasks/${record.packName}.json`)
      .then(r => (r.ok ? r.json() : null))
      .catch(() => null);
    if (pack) docs.push(pack);
  }
  show(docs);
}
async function showFiles(files) {
  const list = [...files];
  if (!list.length) return;
  if (list.some(file => file.size > 20_000_000)) return problem('That file is over 20 MB, which is larger than any record.');
  showText(await Promise.all(list.map(file => file.text())));
}
async function showAccepted(id) {
  const path = `community/approved/${id}.json`,
    response = await fetch(path);
  if (!response.ok) return problem('No accepted record with that fingerprint was found.');
  const origin = el('p', undefined, 'record-links');
  origin.append(link('Download this file', path));
  const config = await fetch('community/project.json')
    .then(r => (r.ok ? r.json() : {}))
    .catch(() => ({}));
  const repository = repositoryInfo(config, location.href);
  if (repository) origin.append(link('Open it on GitHub ↗', `${repository.url}/blob/main/${path}`));
  origin.append(link('View another file', 'record.html'));
  show([await response.json()], origin);
}

const zone = $('drop');
for (const type of ['dragenter', 'dragover'])
  addEventListener(type, event => {
    event.preventDefault();
    zone.classList.add('over');
  });
addEventListener('dragleave', event => {
  if (!event.relatedTarget) zone.classList.remove('over');
});
addEventListener('drop', event => {
  event.preventDefault();
  zone.classList.remove('over');
  showFiles(event.dataTransfer.files);
});
$('pick').onchange = event => showFiles(event.target.files);
$('show-pasted').onclick = () => $('pasted').value.trim() && showText([$('pasted').value]);
const id = new URLSearchParams(location.search).get('id');
if (/^[a-f0-9]{64}$/.test(id || '')) {
  document.body.classList.add('linked'); // a shared link opens straight on the record, without the drop zone
  showAccepted(id).catch(() => problem('The record could not be loaded.'));
}
