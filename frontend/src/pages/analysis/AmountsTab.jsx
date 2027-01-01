import { Coins, Info, Receipt, TrendingDown, TrendingUp } from 'lucide-react';

import { DOC, DOC_TYPES } from '../../lib/status.js';
import { fmtDate, fmtMoney, fmtRate } from '../../lib/format.js';
import { TOTAL_FIELDS, checkTotal, docByType, invoiceGap } from '../../lib/comparison.js';

import { Card } from '../../components/ui/Card.jsx';
import { Badge, DocTag } from '../../components/ui/Badge.jsx';
import { KpiCard } from '../../components/ui/Widgets.jsx';

export default function AmountsTab({ ctx }) {
  const { analysis: a, comparison: c } = ctx;
  const docs = DOC_TYPES.map((t) => ({ type: t, doc: docByType(a, t) })).filter((x) => x.doc);
  const currency = docByType(a, 'PO')?.currency || docs.map((d) => d.doc.currency).find(Boolean) || '';
  const gap = invoiceGap(c);
  const fields = TOTAL_FIELDS.filter(([f]) => docs.some(({ doc }) => doc.totals?.[f] !== null && doc.totals?.[f] !== undefined));

  const orderedNet = docByType(a, 'PO')?.totals?.netSubtotal ?? docByType(a, 'PO')?.totals?.subtotal;
  const invoicedNet = docByType(a, 'Invoice')?.totals?.netSubtotal ?? docByType(a, 'Invoice')?.totals?.subtotal;

  return (
    <div className="stack">
      <div className="kpi-grid">
        <KpiCard label={`Ordered, before tax ${currency ? `(${currency})` : ''}`} value={fmtMoney(orderedNet)} icon={Receipt} />
        <KpiCard
          label={`Invoiced, before tax ${currency ? `(${currency})` : ''}`}
          value={gap.hasInvoice ? fmtMoney(invoicedNet) : '—'}
          icon={Coins}
        />
        <KpiCard
          label="Net gap invoiced / ordered"
          value={gap.delta ? `${gap.delta > 0 ? '+' : '−'}${fmtMoney(Math.abs(gap.delta))}` : gap.hasInvoice ? '0' : '—'}
          tone={gap.delta ? 'err' : 'neutral'}
          icon={gap.delta > 0 ? TrendingUp : TrendingDown}
          hint={
            gap.delta
              ? gap.delta > 0
                ? 'Over-invoiced on the matched lines'
                : 'Under-invoiced on the matched lines'
              : 'On the matched lines'
          }
        />
        <KpiCard
          label="Ordered, not invoiced"
          value={gap.hasInvoice ? fmtMoney(gap.notInvoiced) : '—'}
          tone={gap.notInvoiced ? 'warn' : 'neutral'}
          icon={Receipt}
          hint="Amount of the PO lines absent from the invoice"
        />
      </div>

      <Card
        title="Comparison of the totals"
        subtitle="Values after the arithmetic check: a total absent from the document may have been rebuilt from its lines."
        padded={false}
      >
        {fields.length ? (
          <div className="table-scroll">
            <table className="table table-totals">
              <thead>
                <tr>
                  <th>Field</th>
                  {docs.map(({ type, doc }) => (
                    <th key={type} className="text-right">
                      <div className="th-doc">
                        <span><DocTag type={type} size="sm" /> {DOC[type].short}</span>
                        <small>
                          {doc.number || '—'} · {fmtDate(doc.date)}
                        </small>
                      </div>
                    </th>
                  ))}
                  <th className="text-center">Result</th>
                </tr>
              </thead>
              <tbody>
                {fields.map(([f, label, kind]) => {
                  const chk = checkTotal(f, kind, docs);
                  return (
                    <tr key={f} className={chk.tone === 'err' ? 'row-bad' : ''}>
                      <td className="cell-strong">{label}</td>
                      {docs.map(({ type, doc }) => {
                        const v = doc.totals?.[f];
                        return (
                          <td key={type} className="text-right mono">
                            {v === null || v === undefined ? '—' : kind === 'rate' ? fmtRate(v) : fmtMoney(v)}
                          </td>
                        );
                      })}
                      <td className="text-center">
                        <Badge tone={chk.tone}>{chk.label}</Badge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="table-empty">No total on these documents.</div>
        )}
      </Card>

      <div className="note note-inline">
        <Info size={16} />
        The purchase order is the reference. A delivery note usually has no amounts. The
        tolerance follows the number of decimals printed on the documents.
      </div>
    </div>
  );
}
