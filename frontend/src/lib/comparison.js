/* Reads the result of the comparison (analysis.comparison). Nothing is calculated again:
 * these functions only rearrange the result of the engine for the screen. The one exception
 * is the cross-check of the totals (`checkTotal`). */

import { DOC, PAIR_OF, TARGET_TYPES } from './status.js';
import { fmtMoney, fmtQty, fmtRate, plural } from './format.js';

export const isPoProduct = (p) => p.key?.startsWith('PO:');
export const isExtraProduct = (p) => p.key?.startsWith('EXTRA:');

export const lineNo = (origin) => (origin === null || origin === undefined ? '—' : origin + 1);
export const originsOf = (line) => line?.source_lines || [];
export const lineKey = (type, origins) => `${type}:${origins.join(',')}`;

export function docByType(analysis, type) {
  return (analysis?.document_details || []).find((d) => d.type === type);
}

export function presentTargets(comparison) {
  return TARGET_TYPES.filter((t) => comparison?.documents?.[t]);
}

/* A product of the PO is matched if it has at least one counterpart. */
export function isMatchedProduct(p) {
  if (!isPoProduct(p)) return false;
  const pairs = Object.values(p.pairs || {});
  return !(pairs.length && pairs.every((x) => x.status === 'missing'));
}

/* Fields with a mismatch, by document: { PO: Set, DN: Set, Invoice: Set }. */
export function gapFields(p) {
  const out = { PO: new Set(), DN: new Set(), Invoice: new Set() };
  for (const t of TARGET_TYPES) {
    for (const ax of p.pairs?.[PAIR_OF[t]]?.axes || []) {
      if (ax.status === 'mismatch') {
        out[t].add(ax.field);
        out.PO.add(ax.field);
      }
    }
  }
  return out;
}

/* A product in words: title and details. */
export function productSummary(p) {
  const s = p.status;
  if (s === 'match') return { title: 'Match', details: ['Quantities and prices agree'] };
  if (s === 'not_comparable') {
    return { title: 'Not comparable', details: ['Values absent from one of the documents'] };
  }
  if (s === 'ambiguous') {
    const n = Object.values(p.pairs || {}).filter((x) => x.status === 'ambiguous').length;
    return {
      title: 'Match to settle',
      details: [n > 1 ? 'Two matches to settle' : 'Several candidate lines'],
    };
  }
  if (s === 'extra') {
    const details = Object.keys(p.lines || {}).map((t) => {
      return p.pairs?.[PAIR_OF[t]]?.detached ? `${DOC[t].tag}: detached by the operator` :
      `${DOC[t].tag}: not on the PO`;
    });
    return { title: 'Not ordered', details };
  }

  const details = [];
  let title = 'Mismatch';
  for (const t of TARGET_TYPES) {
    const pair = p.pairs?.[PAIR_OF[t]];
    if (!pair) continue;
    if (pair.status === 'missing') {
      details.push(t === 'DN' ? 'Not delivered' : 'Not invoiced');
      if (title === 'Mismatch') title = t === 'DN' ? 'Not delivered' : 'Not invoiced';
      continue;
    }
    for (const ax of pair.axes || []) {
      if (ax.status !== 'mismatch') continue;
      const n = parseFloat(ax.signed_gap);
      const sign = n > 0 ? '+' : '−';
      const abs = Math.abs(n);
      const tag = DOC[t].tag;
      if (ax.field === 'quantity') {
        title = 'Quantity mismatch';
        details.push(
          `${tag}: ${fmtQty(ax.compared_value)} of ${fmtQty(ax.reference_value)} (${sign}${fmtQty(String(abs))})`,
        );
      } else if (ax.field === 'unitPrice') {
        title = 'Price mismatch';
        details.push(`${tag}: ${sign}${fmtMoney(abs)} per unit`);
      } else if (ax.field === 'amount') {
        if (title === 'Mismatch') title = 'Amount mismatch';
        details.push(`${tag}: amount ${sign}${fmtMoney(abs)}`);
      } else if (ax.field === 'discountRate') {
        if (title === 'Mismatch') title = 'Discount mismatch';
        details.push(`${tag}: discount ${fmtRate(ax.compared_value)}% instead of ${fmtRate(ax.reference_value)}%`);
      }
    }
  }
  return { title, details: details.length ? details : ['Mismatch found'] };
}

export function statusCounts(products = []) {
  const out = { match: 0, 'mismatch': 0, missing: 0, extra: 0, ambiguous: 0, not_comparable: 0 };
  for (const p of products) if (p.status in out) out[p.status] += 1;
  return out;
}

/* Lines of the PO, for the "assign to…" lists. */
export function poLineOptions(comparison) {
  return (comparison?.products || [])
    .filter(isPoProduct)
    .map((p) => {
      const l = p.lines.PO;
      const origins = originsOf(l);
      return {
        origin: origins[0],
        origins,
        line: l,
        status: p.status,
        label: `PO line ${lineNo(origins[0])}: ${l.reference || 'no ref.'} · ${l.description || ''}`,
      };
    })
    .filter((o) => o.origin !== undefined)
    .sort((a, b) => a.origin - b.origin);
}

/* All the lines of a document, read from the comparison: matched lines, lines not on the PO
 * and candidates of an ambiguity. Each line has its context (what it is matched with, and
 * how). */
export function documentLines(comparison, type) {
  const out = new Map();
  const add = (line, context) => {
    const origins = originsOf(line);
    const key = lineKey(type, origins);
    const prev = out.get(key);
    if (!prev || (prev.context.kind !== 'ambiguous' && context.kind === 'ambiguous')) {
      out.set(key, { key, type, origins, line, context });
    }
  };

  for (const p of comparison?.products || []) {
    const l = p.lines?.[type];
    if (!l) continue;
    if (type === 'PO') {
      add(l, { kind: 'po', status: p.status, productKey: p.key });
    } else if (isPoProduct(p)) {
      const pair = p.pairs?.[PAIR_OF[type]] || {};
      add(l, {
        kind: 'matched',
        status: pair.status,
        productKey: p.key,
        poOrigin: originsOf(p.lines.PO)[0],
        poLine: p.lines.PO,
      });
    } else {
      add(l, {
        kind: p.pairs?.[PAIR_OF[type]]?.detached ? 'detached' : 'extra',
        status: 'extra',
        productKey: p.key,
      });
    }
  }

  if (type !== 'PO') {
    for (const amb of comparison?.ambiguities || []) {
      if (amb.pair !== PAIR_OF[type]) continue;
      for (const cand of amb.candidates || []) {
        if (out.has(lineKey(type, originsOf(cand)))) continue;
        add(cand, {
          kind: 'ambiguous',
          status: 'ambiguous',
          poOrigin: originsOf(amb)[0],
          poLabel: amb.reference,
        });
      }
    }
  }

  return [...out.values()].sort((a, b) => (a.origins[0] ?? 1e9) - (b.origins[0] ?? 1e9));
}

/* Lines to handle: PO lines without a match, lines not on the PO, candidates of an ambiguity. */
export function looseItems(comparison) {
  const items = [];
  for (const p of comparison?.products || []) {
    if (isPoProduct(p) && !isMatchedProduct(p)) {
      const reasons = Object.keys(p.pairs || {}).map((k) => (k === 'PO↔DN' ? 'Not delivered' : 'Not invoiced'));
      items.push({ type: 'PO', line: p.lines.PO, reason: reasons.join(' · '), tone: 'err' });
    }
    if (isExtraProduct(p)) {
      for (const [t, l] of Object.entries(p.lines || {})) {
        const detached = Boolean(p.pairs?.[PAIR_OF[t]]?.detached);
        items.push({
          type: t,
          line: l,
          reason: detached ? 'Detached by the operator' : 'Not on the PO',
          tone: detached ? 'edit' : 'err',
        });
      }
    }
  }
  for (const amb of comparison?.ambiguities || []) {
    if (!amb.pair.startsWith('PO↔')) continue;
    const t = amb.pair.split('↔')[1];
    for (const cand of amb.candidates || []) {
      items.push({
        type: t,
        line: cand,
        reason: `Candidate for PO line ${lineNo(originsOf(amb)[0])}`,
        tone: 'warn',
        suggestedPo: originsOf(amb)[0],
      });
    }
  }
  // the same line can be reported twice: the most useful entry is kept
  const seen = new Map();
  for (const it of items) {
    const key = lineKey(it.type, originsOf(it.line));
    const prev = seen.get(key);
    if (!prev || (prev.suggestedPo === undefined && it.suggestedPo !== undefined)) {
      seen.set(key, { ...it, key, origins: originsOf(it.line) });
    }
  }
  return [...seen.values()];
}

/* ----------------------------------------------------------- totals */

export const TOTAL_FIELDS = [
  ['subtotal', 'Subtotal', 'money'],
  ['totalDiscount', 'Discount', 'money'],
  ['netSubtotal', 'Net subtotal', 'money'],
  ['vatRate', 'VAT rate (%)', 'rate'],
  ['vatAmount', 'VAT', 'money'],
  ['stampDuty', 'Stamp duty', 'money'],
  ['totalInclTax', 'Total incl. tax', 'money'],
  ['amountDue', 'Amount due', 'money'],
];

function decCount(v) {
  const s = String(v);
  const i = s.indexOf('.');
  return i < 0 ? 0 : s.length - i - 1;
}

/* Cross-check of one total between the documents. The PO is the reference when it has the
 * field. The tolerance comes from the coarsest printed precision, with a floor of 0.05% on
 * amounts (same rules as the PDF report). */
export function checkTotal(field, kind, docs) {
  const vals = docs
    .map(({ type, doc }) => ({ type, raw: doc?.totals?.[field] }))
    .filter((x) => x.raw !== null && x.raw !== undefined && String(x.raw).trim() !== '');
  if (vals.length < 2) return { tone: 'muted', label: 'Not compared' };
  const ref = vals.find((x) => x.type === 'PO') || vals[0];
  const refN = parseFloat(ref.raw);
  const quantum = 10 ** -Math.min(...vals.map((x) => decCount(x.raw)));
  const tol = kind === 'rate' ? quantum : Math.max(quantum, Math.abs(refN) * 0.0005);
  let worst = 0;
  for (const x of vals) {
    if (x === ref) continue;
    const delta = parseFloat(x.raw) - refN;
    if (Math.abs(delta) > tol && Math.abs(delta) > Math.abs(worst)) worst = delta;
  }
  if (worst === 0) return { tone: 'ok', label: 'Match' };
  const sign = worst > 0 ? '+' : '−';
  const abs = kind === 'rate' ? fmtRate(Math.abs(worst).toFixed(4)) : fmtMoney(Math.abs(worst));
  return { tone: 'err', label: `${sign}${abs}` };
}

/* Net gap invoiced / ordered, on the matched lines. */
export function invoiceGap(comparison) {
  let delta = 0;
  let notInvoiced = 0;
  let hasInvoice = false;
  for (const p of comparison?.products || []) {
    const pair = p.pairs?.['PO↔Invoice'];
    if (!pair) continue;
    hasInvoice = true;
    if (pair.status === 'missing') notInvoiced += parseFloat(p.lines.PO?.amount) || 0;
    for (const ax of pair.axes || []) {
      if (ax.field === 'amount' && ax.status === 'mismatch') delta += parseFloat(ax.signed_gap) || 0;
    }
  }
  return { hasInvoice, delta, notInvoiced };
}

/* Overall verdict of an analysis (same logic as the PDF report). */
export function globalVerdict(analysis) {
  const c = analysis?.comparison;
  if (analysis?.status === 'out_of_scope') {
    return { tone: 'muted', title: 'Document out of scope', text: 'The PDF does not hold a purchase order with a delivery note or an invoice.' };
  }
  if (!c || c.status === 'impossible') {
    return { tone: 'err', title: 'Comparison impossible', text: c?.message || 'No comparison available.' };
  }
  const t = c.totals || {};
  if (t.ambiguous) {
    return {
      tone: 'warn',
      title: 'Review needed',
      text: `${plural(t.ambiguous, 'match', 'matches')} to settle before a conclusion.`,
    };
  }
  if (t.mismatches) {
    return {
      tone: 'err',
      title: `${plural(t.mismatches, 'mismatch', 'mismatches')} found`,
      text: `${t.matches} of ${plural(t.products, 'product')} match.`,
    };
  }
  return { tone: 'ok', title: 'The documents agree', text: `${plural(t.products, 'product')} checked, no mismatch.` };
}
