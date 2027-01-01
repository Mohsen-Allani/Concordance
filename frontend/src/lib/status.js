/* Internal keys of the backend -> labels and tones on screen. Tones: ok | err | warn | info | muted | edit. */

import { plural } from './format.js';

export const DOC_TYPES = ['PO', 'DN', 'Invoice'];
export const TARGET_TYPES = ['DN', 'Invoice'];

export const DOC = {
  PO: { tag: 'PO', label: 'Purchase order', short: 'Order' },
  DN: { tag: 'DN', label: 'Delivery note', short: 'Delivery' },
  Invoice: { tag: 'INV', label: 'Invoice', short: 'Invoice' },
};

export const PAIR_OF = { DN: 'PO↔DN', Invoice: 'PO↔Invoice' };

/* Overall status of an analysis (row of the history, or detail). */
export function analysisStatus(a) {
  const mismatches = a?.totals?.mismatches || 0;
  switch (a?.status) {
    case 'needs_review':
      return { key: 'review', label: 'To review', tone: 'warn' };
    case 'out_of_scope':
      return { key: 'scope', label: 'Out of scope', tone: 'muted' };
    case 'failed':
      return { key: 'error', label: 'Failed', tone: 'err' };
    case 'running':
      return { key: 'running', label: 'Running', tone: 'info' };
    default:
      if (mismatches > 0) {
        return { key: 'gaps', label: plural(mismatches, 'mismatch', 'mismatches'), tone: 'err' };
      }
      return { key: 'ok', label: 'Match', tone: 'ok' };
  }
}

/* Status of a product or of a pair (L8). */
export const PRODUCT_STATUS = {
  match: { label: 'Match', tone: 'ok' },
  mismatch: { label: 'Mismatch', tone: 'err' },
  missing: { label: 'Missing', tone: 'err' },
  extra: { label: 'Extra', tone: 'err' },
  ambiguous: { label: 'To settle', tone: 'warn' },
  not_comparable: { label: 'Not comparable', tone: 'muted' },
};

export function productStatus(key) {
  return PRODUCT_STATUS[key] || { label: key || '—', tone: 'muted' };
}

/* Verdict of the arithmetic validation of a document (L7). */
export const L7_VERDICT = {
  ok: { label: 'Valid', tone: 'ok', hint: 'The whole arithmetic chain is checked' },
  corrected: { label: 'Corrected', tone: 'info', hint: 'Values rebuilt by the solver' },
  review: { label: 'To check', tone: 'warn', hint: 'The amounts do not add up' },
};

export function l7Verdict(key) {
  return L7_VERDICT[key] || { label: key || '—', tone: 'muted', hint: '' };
}

/* Header checks (parties, cross-references, dates). */
export const CHECK_STATUS = {
  ok: { label: 'Match', tone: 'ok' },
  warning: { label: 'To check', tone: 'warn' },
  skipped: { label: 'Not checked', tone: 'muted' },
};

export const FIELD_LABEL = {
  reference: 'Reference',
  description: 'Description',
  unit: 'Unit',
  quantity: 'Quantity',
  unitPrice: 'Unit price',
  discountRate: 'Discount (%)',
  amount: 'Amount',
};

export const NATURE_LABEL = {
  UNDER_DELIVERY: 'Under-delivery',
  OVER_DELIVERY: 'Over-delivery',
};
