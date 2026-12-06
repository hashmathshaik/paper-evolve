/** Turns a Paper Evolve JSON file into plain cards a page can print. No DOM here, so the checks can run it. */
const squash = text =>
  String(text ?? '')
    .split(/\s+/)
    .filter(Boolean)
    .join(' ');
const https = value => (typeof value === 'string' && /^https:\/\/\S+$/i.test(value) ? value : '');
const isObject = value => Boolean(value) && typeof value === 'object' && !Array.isArray(value);

/** accepted: pack + submission + review in one file. submission: a contributor's decisions. pack: pairs waiting for a review. */
export function classify(doc) {
  if (!isObject(doc)) return null;
  if (isObject(doc.pack) && Array.isArray(doc.pack.tasks) && isObject(doc.submission) && isObject(doc.review))
    return 'accepted';
  if (isObject(doc.submission) && Array.isArray(doc.submission.decisions)) return 'submission';
  if (Array.isArray(doc.decisions) && isObject(doc.contributor)) return 'submission';
  if (Array.isArray(doc.tasks)) return 'pack';
  return null;
}

function paper(task, side, passages) {
  const state = task?.state?.['paper_' + side] || {},
    own = passages.find(p => String(p.id).startsWith(side + '_')) || {};
  return {
    title: state.title || own.paper_title || '',
    year: state.year || '',
    venue: state.venue || '',
    abstract: state.abstract || '',
    url: https(task?.sources?.[side]?.url) || https(own.origin_url),
  };
}

function quote(entry, task, passages) {
  const source = String(entry?.source ?? ''),
    passage = passages.find(p => p.id === source),
    state = task?.state || {},
    fixed = {
      a_abstract: state.paper_a?.abstract,
      b_abstract: state.paper_b?.abstract,
      citing_sentence: state.citing_sentence,
    },
    text = passage ? passage.text : fixed[source],
    pdf = https(passage?.url);
  return {
    quote: String(entry?.quote ?? ''),
    side: source.startsWith('a_') ? 'earlier' : 'later',
    where: passage
      ? `Page ${passage.page}` + (source.startsWith('b_citation') ? ' · where it cites the earlier paper' : '')
      : source === 'citing_sentence'
        ? 'Citing sentence'
        : source.endsWith('_abstract')
          ? 'Abstract'
          : source,
    url: pdf && passage.page && !pdf.includes('#') ? `${pdf}#page=${passage.page}` : pdf,
    // The same rule as the validator: the quote must appear in the recorded source text, ignoring line breaks.
    found: typeof text === 'string' && text ? squash(text).includes(squash(entry?.quote)) : null,
    document: passage?.document_sha256 || '',
  };
}

function card(task, row) {
  const packed = task?.state?.source_evidence?.passages,
    passages = [...(Array.isArray(packed) ? packed : []), ...(row?.source_material?.passages || [])].filter(isObject),
    decision = isObject(row?.decision) ? row.decision : null;
  return {
    taskId: task?.id || row?.task_id || '',
    taskSha: task?.sha256 || row?.task_sha256 || '',
    earlier: paper(task, 'a', passages),
    later: paper(task, 'b', passages),
    decided: Boolean(decision),
    related: decision?.related === true,
    relations: (Array.isArray(decision?.relations) ? decision.relations : []).map(r => ({
      type: String(r?.type ?? ''),
      confidence: Number(r?.confidence),
    })),
    basis: String(decision?.basis ?? '').replaceAll('_', ' '),
    reason: decision?.reason || '',
    inherited: decision?.inherited || '',
    changed: decision?.changed || '',
    evidence: (Array.isArray(decision?.evidence) ? decision.evidence : []).map(e => quote(e, task, passages)),
  };
}

/** One or more parsed files, for example a submission dropped together with its task pack. */
export function readRecord(docs) {
  const kinds = docs.map(classify),
    pick = kind => docs[kinds.indexOf(kind)];
  const accepted = pick('accepted'),
    envelope = accepted || pick('submission'),
    pack = accepted ? accepted.pack : pick('pack');
  if (!envelope && !pack) return null;
  const submission = envelope ? envelope.submission || envelope : null,
    tasks = new Map((pack?.tasks || []).filter(isObject).map(task => [task.id, task])),
    rows = submission ? submission.decisions.filter(isObject) : [];
  const cards = submission ? rows.map(row => card(tasks.get(row.task_id), row)) : [...tasks.values()].map(t => card(t));
  const quotes = cards.flatMap(c => c.evidence);
  return {
    kind: accepted ? 'accepted' : submission ? 'submission' : 'pack',
    topic: pack?.topic || '',
    area: pack?.area || '',
    packName: typeof envelope?.pack === 'string' ? envelope.pack : '',
    hasPack: Boolean(pack),
    contributor: isObject(submission?.contributor) ? submission.contributor : null,
    review: accepted ? accepted.review : null,
    fingerprint: accepted?.submission_sha256 || '',
    undecided: submission ? Math.max(0, tasks.size - rows.length) : 0,
    quotes: {
      total: quotes.length,
      found: quotes.filter(q => q.found === true).length,
      missing: quotes.filter(q => q.found === false).length,
    },
    cards,
  };
}
