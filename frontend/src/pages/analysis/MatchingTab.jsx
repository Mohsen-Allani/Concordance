import { Fragment, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Check, ChevronDown, ChevronRight } from 'lucide-react';

import { DOC, DOC_TYPES, PAIR_OF, productStatus } from '../../lib/status.js';
import { fmtMoney, fmtQty } from '../../lib/format.js';
import {
  gapFields,
  isPoProduct,
  lineKey,
  lineNo,
  originsOf,
  presentTargets,
  productSummary,
  statusCounts,
} from '../../lib/comparison.js';

import { Card } from '../../components/ui/Card.jsx';
import Button from '../../components/ui/Button.jsx';
import { Badge, DocTag, ProductStatusBadge } from '../../components/ui/Badge.jsx';
import { FilterChips, SearchInput } from '../../components/ui/Widgets.jsx';
import { EmptyState } from '../../components/ui/Feedback.jsx';
import { AxesTable, LineActions, LineTable } from './shared.jsx';

const FILTERS = {
  all: () => true,
  mismatches: (p) => ['mismatch', 'missing', 'extra'].includes(p.status),
  ambiguous: (p) => p.status === 'ambiguous',
  match: (p) => p.status === 'match',
  not_comparable: (p) => p.status === 'not_comparable',
};

/* Candidates of an ambiguity, each with a "Choose" button. */
export function CandidateList({ candidates, type, poOrigin, ctx }) {
  const chosen = (cand) =>
    ctx.ops.some(
      (op) => op.kind === 'assign' && op.doc === type && op.po === poOrigin &&
        op.srcs.join(',') === originsOf(cand).join(','),
    );
  return (
    <table className="table table-compact">
      <thead>
        <tr>
          <th className="col-no">Line</th>
          <th>Reference</th>
          <th>Description</th>
          <th className="text-right">Qty</th>
          <th className="text-right">Unit price</th>
          <th className="text-right">Amount</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {candidates.map((cand) => (
          <tr key={originsOf(cand).join(',')}>
            <td className="mono text-muted">{originsOf(cand).map(lineNo).join('+')}</td>
            <td className="mono">{cand.reference || '—'}</td>
            <td>{cand.description || '—'}</td>
            <td className="text-right mono">{fmtQty(cand.quantity)}</td>
            <td className="text-right mono">{fmtMoney(cand.unitPrice)}</td>
            <td className="text-right mono">{fmtMoney(cand.amount)}</td>
            <td className="text-right">
              {chosen(cand) ? (
                <Badge tone="edit" dot={false}>
                  <Check size={12} /> Chosen </Badge>
              ) : (
                <Button
                  size="xs"
                  variant="primary"
                  onClick={() => ctx.addOp({ kind: 'assign', doc: type, srcs: originsOf(cand), po: poOrigin })}
                >
                  Choose
                </Button>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ProductDetail({ p, ctx }) {
  const bad = gapFields(p);
  const poOrigin = originsOf(p.lines.PO)[0];
  const rows = [];

  for (const t of DOC_TYPES) {
    const l = p.lines?.[t];
    if (l) {
      const origins = originsOf(l);
      const pair = p.pairs?.[PAIR_OF[t]];
      rows.push({
        key: lineKey(t, origins),
        type: t,
        origins,
        line: l,
        badFields: bad[t],
        actions: (
          <LineActions
            type={t}
            origins={origins}
            line={l}
            ctx={ctx}
            canDetach={t !== 'PO' && !pair?.detached}
            currentPo={isPoProduct(p) && t !== 'PO' ? poOrigin : undefined}
          />
        ),
      });
      continue;
    }
    if (t === 'PO') continue;
    const pair = p.pairs?.[PAIR_OF[t]];
    if (pair?.status === 'missing') {
      rows.push({
        key: `${t}-ghost`,
        type: t,
        ghost: { tone: 'err', title: t === 'DN' ? 'Not delivered' : 'Not invoiced', text: 'no matching line' },
      });
    } else if (pair?.status === 'ambiguous') {
      rows.push({
        key: `${t}-ghost`,
        type: t,
        ghost: { tone: 'warn', title: 'Ambiguous', text: `${(pair.candidates || []).length} candidates, see below` },
      });
    }
  }

  const pairs = Object.entries(p.pairs || {});
  return (
    <div className="product-detail">
      <LineTable rows={rows} ctx={ctx} />
      <div className="pair-grid">
        {pairs.map(([key, pair]) => {
          const [left, right] = key.split('↔');
          const s = productStatus(pair.status);
          return (
            <div key={key} className="pair-card">
              <div className="pair-card-head">
                <span className="nowrap">
                  <DocTag type={left} size="sm" />
                  <span className="pair-arrow">↔</span>
                  <DocTag type={right} size="sm" />
                </span>
                <Badge tone={s.tone}>{s.label}</Badge>
                {pair.match_score !== undefined && (
                  <span className="text-muted small">
                    match score <b className="mono">{pair.match_score}</b>
                  </span>
                )}
              </div>
              {pair.axes && <AxesTable axes={pair.axes} left={DOC[left]?.tag} right={DOC[right]?.tag} />}
              {pair.message && <p className="pair-message">{pair.message}</p>}
              {pair.inferred && <p className="pair-message">Deduced: {pair.inferred}.</p>}
              {pair.status === 'ambiguous' && (
                <>
                  <p className="pair-message">{pair.reason}. Choose the right line:</p>
                  <CandidateList candidates={pair.candidates || []} type={right} poOrigin={poOrigin} ctx={ctx} />
                </>
              )}
              {(pair.evidence || []).length > 0 && (
                <ul className="proofs">
                  {pair.evidence.map((pr) => (
                    <li key={pr}>{pr}</li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function MatchingTab({ ctx }) {
  const c = ctx.comparison;
  const [params, setParams] = useSearchParams();
  const filter = params.get('filter') || 'all';
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(() => new Set());
  const targets = presentTargets(c);

  const counts = statusCounts(c.products);
  const options = [
    { key: 'all', label: 'All', count: c.products.length },
    { key: 'mismatches', label: 'Mismatches', tone: 'err', count: counts['mismatch'] + counts.missing + counts.extra },
    { key: 'ambiguous', label: 'To settle', tone: 'warn', count: counts.ambiguous },
    { key: 'match', label: 'Match', tone: 'ok', count: counts.match },
    { key: 'not_comparable', label: 'Not comparable', count: counts.not_comparable },
  ];

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return c.products.filter((p) => {
      if (!(FILTERS[filter] || FILTERS.all)(p)) return false;
      if (!q) return true;
      return `${p.reference || ''} ${p.description || ''}`.toLowerCase().includes(q);
    });
  }, [c.products, filter, query]);

  const toggle = (key) =>
    setOpen((s) => {
      const n = new Set(s);
      if (n.has(key)) n.delete(key);
      else n.add(key);
      return n;
    });

  const qty = (p, t) => (p.lines?.[t] ? fmtQty(p.lines[t].quantity) : '·');
  const bad = (p, t, f) => (p.pairs?.[PAIR_OF[t]]?.axes || []).some((ax) => ax.field === f && ax.status === 'mismatch');

  return (
    <Card padded={false}>
      <div className="toolbar">
        <FilterChips
          value={filter}
          onChange={(k) => setParams(k === 'all' ? { tab: 'matching' } : { tab: 'matching', filter: k }, { replace: true })}
          options={options}
        />
        <div className="toolbar-right">
          <button
            className="link small"
            onClick={() => setOpen(open.size ? new Set() : new Set(rows.map((p) => p.key)))}
          >
            {open.size ? 'Close all' : 'Open all'}
          </button>
          <SearchInput value={query} onChange={setQuery} placeholder="Reference or description" />
        </div>
      </div>

      {!rows.length ? (
        <EmptyState title="No product" text="No product matches this filter." />
      ) : (
        <div className="table-scroll">
          <table className="table table-products">
            <thead>
              <tr>
                <th className="col-toggle" />
                <th>Status</th>
                <th>Reference</th>
                <th>Description</th>
                <th className="text-right">PO qty</th>
                {targets.map((t) => (
                  <th key={t} className="text-right">{DOC[t].tag} qty</th>
                ))}
                <th className="text-right">PO price</th>
                {targets.includes('Invoice') && <th className="text-right">INV price</th>}
                <th>Finding</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => {
                const isOpen = open.has(p.key);
                const sum = productSummary(p);
                return (
                  <Fragment key={p.key}>
                    <tr className={`row-product ${isOpen ? 'row-open' : ''} row-tone-${productStatus(p.status).tone}`} onClick={() => toggle(p.key)}>
                      <td>{isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}</td>
                      <td><ProductStatusBadge status={p.status} /></td>
                      <td className="mono">{p.reference || '—'}</td>
                      <td className="cell-description">{p.description || '—'}</td>
                      <td className="text-right mono">{qty(p, 'PO')}</td>
                      {targets.map((t) => (
                        <td key={t} className={`text-right mono ${bad(p, t, 'quantity') ? 'cell-bad' : ''}`}>{qty(p, t)}</td>
                      ))}
                      <td className="text-right mono">{p.lines?.PO ? fmtMoney(p.lines.PO.unitPrice) : '·'}</td>
                      {targets.includes('Invoice') && (
                        <td className={`text-right mono ${bad(p, 'Invoice', 'unitPrice') ? 'cell-bad' : ''}`}>
                          {p.lines?.Invoice ? fmtMoney(p.lines.Invoice.unitPrice) : '·'}
                        </td>
                      )}
                      <td className="cell-summary">
                        <strong>{sum.title}</strong>
                        <span>{sum.details.join(' · ')}</span>
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="row-detail">
                        <td colSpan={7 + targets.length + (targets.includes('Invoice') ? 1 : 0)}>
                          <ProductDetail p={p} ctx={ctx} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
