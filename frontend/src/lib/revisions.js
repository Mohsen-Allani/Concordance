/* Revisions of the operator, in the format of PATCH /api/analyses/{id}/revisions
 * (docs/api.md):
 *
 *   {
 *     "corrections": { "DN": { "3": { "quantity": "60" } } },
 *     "matches":     { "PO↔DN": { "assignments": { "0": [2, 4] }, "detached": [5] } }
 *   }
 *
 * The indexes are those of the original lines (0, 1, 2…). The body sent is the COMPLETE
 * state: the revisions already saved, with the pending changes applied on top. Removing a
 * change means removing it from the list and applying the rest again. */

import { DOC, FIELD_LABEL, PAIR_OF } from './status.js';

export function baseRevisions(analysis) {
  const r = analysis?.revisions ? structuredClone(analysis.revisions) : {};
  r.corrections = r.corrections || {};
  r.matches = r.matches || {};
  return r;
}

function spec(state, pair) {
  const r = state.matches;
  r[pair] = r[pair] || {};
  r[pair].assignments = r[pair].assignments || {};
  r[pair].detached = r[pair].detached || [];
  return r[pair];
}

/* A line assigned again leaves its earlier assignments. */
function removeEverywhere(s, srcs) {
  for (const [po, list] of Object.entries(s.assignments)) {
    s.assignments[po] = list.filter((j) => !srcs.includes(j));
    if (!s.assignments[po].length) delete s.assignments[po];
  }
  s.detached = s.detached.filter((j) => !srcs.includes(j));
}

function applyOp(state, op) {
  if (op.kind === 'assign') {
    const s = spec(state, PAIR_OF[op.doc]);
    removeEverywhere(s, op.srcs);
    const key = String(op.po);
    const list = s.assignments[key] || [];
    for (const j of op.srcs) if (!list.includes(j)) list.push(j);
    s.assignments[key] = list.sort((a, b) => a - b);
  } else if (op.kind === 'detach') {
    const s = spec(state, PAIR_OF[op.doc]);
    removeEverywhere(s, op.srcs);
    for (const j of op.srcs) if (!s.detached.includes(j)) s.detached.push(j);
    s.detached.sort((a, b) => a - b);
  } else if (op.kind === 'correct') {
    const c = state.corrections;
    c[op.doc] = c[op.doc] || {};
    c[op.doc][String(op.origin)] = { ...(c[op.doc][String(op.origin)] || {}), ...op.fields };
  }
}

function cleanup(state) {
  for (const [pair, s] of Object.entries(state.matches)) {
    const empty = !Object.keys(s.assignments || {}).length && !(s.detached || []).length;
    if (empty) delete state.matches[pair];
  }
  return state;
}

export function replay(analysis, ops) {
  const state = baseRevisions(analysis);
  for (const op of ops) applyOp(state, op);
  return cleanup(state);
}

/* Lines touched by the pending changes: "DN:3" and so on. */
export function touchedLines(ops) {
  const out = new Set();
  for (const op of ops) {
    if (op.kind === 'correct') out.add(`${op.doc}:${op.origin}`);
    else for (const j of op.srcs) out.add(`${op.doc}:${j}`);
  }
  return out;
}

export function describeOp(op) {
  const tag = DOC[op.doc]?.tag || op.doc;
  const lines = (srcs) => `line${srcs.length > 1 ? 's' : ''} ${srcs.map((j) => j + 1).join(', ')}`;
  if (op.kind === 'assign') {
    return `${tag} ${lines(op.srcs)} → assigned to PO line ${op.po + 1}`;
  }
  if (op.kind === 'detach') {
    return `${tag} ${lines(op.srcs)} → detached`;
  }
  const fields = Object.entries(op.fields)
    .map(([f, v]) => `${FIELD_LABEL[f] || f} = ${v === '' ? '(empty)' : v}`)
    .join(', ');
  return `${tag} line ${op.origin + 1} corrected: ${fields}`;
}

/* Revisions already saved, in words (audit trail). */
export function describeSaved(revisions) {
  const out = [];
  for (const [doc, byLine] of Object.entries(revisions?.corrections || {})) {
    for (const [origin, fields] of Object.entries(byLine || {})) {
      out.push({ kind: 'correct', text: describeOp({ kind: 'correct', doc, origin: Number(origin), fields }) });
    }
  }
  for (const [pair, s] of Object.entries(revisions?.matches || {})) {
    const doc = pair.split('↔')[1];
    for (const [po, srcs] of Object.entries(s?.assignments || {})) {
      out.push({ kind: 'assign', text: describeOp({ kind: 'assign', doc, srcs, po: Number(po) }) });
    }
    if ((s?.detached || []).length) {
      out.push({ kind: 'detach', text: describeOp({ kind: 'detach', doc, srcs: s.detached }) });
    }
  }
  return out;
}

/* Input rules, the same as on the server (422 otherwise). */
export const FIELD_RULES = {
  quantity: { ok: /^\d+$/, msg: 'Quantity: a positive whole number is expected' },
  unitPrice: { ok: /^\d+([.,]\d+)?$/, msg: 'Unit price: a positive number is expected' },
  amount: { ok: /^\d+([.,]\d+)?$/, msg: 'Amount: a positive number is expected' },
  discountRate: {
    ok: /^\d+([.,]\d+)?$/,
    msg: 'Discount: a number between 0 and 100 is expected',
    bound: (v) => parseFloat(v.replace(',', '.')) <= 100,
  },
};

export const EDITABLE_FIELDS = [
  'reference',
  'description',
  'unit',
  'quantity',
  'unitPrice',
  'discountRate',
  'amount',
];

export function validateField(field, value) {
  const v = String(value ?? '').trim();
  if (!v) return null;
  const rule = FIELD_RULES[field];
  if (!rule) return null;
  if (!rule.ok.test(v) || (rule.bound && !rule.bound(v))) return rule.msg;
  return null;
}
