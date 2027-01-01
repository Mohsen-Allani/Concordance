import { useSearchParams } from 'react-router-dom';
import { Building2, FileText, Info } from 'lucide-react';

import { DOC, DOC_TYPES, l7Verdict, productStatus } from '../../lib/status.js';
import { fmtDate, fmtMoney, fmtRate, plural } from '../../lib/format.js';
import { TOTAL_FIELDS, docByType, documentLines, gapFields, lineNo } from '../../lib/comparison.js';

import { Card } from '../../components/ui/Card.jsx';
import Tabs from '../../components/ui/Tabs.jsx';
import { Badge, DocTag } from '../../components/ui/Badge.jsx';
import { ConfidenceMeter, KeyValue } from '../../components/ui/Widgets.jsx';
import { LineActions, LineTable } from './shared.jsx';

function situation(entry) {
  const { context: cx } = entry;
  if (cx.kind === 'po') {
    const s = productStatus(cx.status);
    return <Badge tone={s.tone}>{s.label}</Badge>;
  }
  if (cx.kind === 'matched') {
    const s = productStatus(cx.status);
    return (
      <span className="situation">
        <Badge tone={s.tone}>{s.label}</Badge>
        <small>PO line {lineNo(cx.poOrigin)}</small>
      </span>
    );
  }
  if (cx.kind === 'ambiguous') {
    return (
      <span className="situation">
        <Badge tone="warn">To settle</Badge>
        <small>candidate for PO line {lineNo(cx.poOrigin)}</small>
      </span>
    );
  }
  if (cx.kind === 'detached') return <Badge tone="edit">Detached</Badge>;
  return <Badge tone="err">Not ordered</Badge>;
}

function PartyBlock({ title, party }) {
  return (
    <div className="party-block">
      <div className="eyebrow">{title}</div>
      <dl className="kv-list">
        <KeyValue label="Name">{party?.name}</KeyValue>
        <KeyValue label="Tax identifier" mono>{party?.taxId}</KeyValue>
        <KeyValue label="Code" mono>{party?.code}</KeyValue>
        <KeyValue label="Address">{party?.address}</KeyValue>
      </dl>
    </div>
  );
}

export default function DocumentsTab({ ctx }) {
  const { analysis: a, comparison: c } = ctx;
  const [params, setParams] = useSearchParams();
  const present = DOC_TYPES.filter((t) => docByType(a, t));
  const type = present.includes(params.get('doc')) ? params.get('doc') : present[0];

  if (!type) {
    return <Card><div className="table-empty">No document was extracted in this analysis.</div></Card>;
  }

  const doc = docByType(a, type);
  const v = l7Verdict(doc.verdict);
  const comparable = c && c.status !== 'impossible';
  const entries = comparable ? documentLines(c, type) : [];

  // Fields with a mismatch, for the lines of this document.
  const badByLine = new Map();
  for (const p of comparable ? c.products : []) {
    const l = p.lines?.[type];
    if (l) badByLine.set((l.source_lines || []).join(','), gapFields(p)[type]);
  }

  const rows = entries.map((e) => ({
    key: e.key,
    type,
    origins: e.origins,
    line: e.line,
    badFields: badByLine.get(e.origins.join(',')),
    status: situation(e),
    actions: (
      <LineActions
        type={type}
        origins={e.origins}
        line={e.line}
        ctx={ctx}
        canDetach={e.context.kind !== 'detached'}
        suggested={e.context.kind === 'ambiguous' ? e.context.poOrigin : undefined}
        currentPo={e.context.kind === 'matched' ? e.context.poOrigin : undefined}
      />
    ),
  }));

  const totals = TOTAL_FIELDS.filter(([f]) => doc.totals?.[f] !== null && doc.totals?.[f] !== undefined);

  return (
    <div className="stack">
      <Tabs
        variant="pill"
        value={type}
        onChange={(t) => setParams({ tab: 'documents', doc: t }, { replace: true })}
        tabs={present.map((t) => ({ key: t, label: DOC[t].label }))}
      />

      <div className="grid-2-1">
        <Card
          title={
            <span className="doc-title">
              <DocTag type={type} /> {DOC[type].label} <span className="mono">{doc.number || 'no number'}</span>
            </span>
          }
          icon={FileText}
        >
          <dl className="kv-grid">
            <KeyValue label="Date">{fmtDate(doc.date)}</KeyValue>
            <KeyValue label="Currency">{doc.currency}</KeyValue>
            <KeyValue label="Type">{doc.is_scanned ? 'Scanned document (cleaned)' : 'Native PDF'}</KeyValue>
            <KeyValue label="Lines read">{doc.line_count}</KeyValue>
            <KeyValue label="Arithmetic check">
              <Badge tone={v.tone} title={v.hint}>{v.label}</Badge>
            </KeyValue>
            <KeyValue label="Confidence">
              <ConfidenceMeter value={doc.confidence} />
            </KeyValue>
          </dl>
          {doc.verdict === 'review' && (
            <div className="alert alert-warn">
              <Info size={16} />
              <div>
                The amounts of this document do not add up. Check the lines below and
                correct a value read wrongly with the pencil button.
              </div>
            </div>
          )}
        </Card>

        <Card title="Totals of the document" padded={false}>
          {totals.length ? (
            <table className="table table-compact">
              <tbody>
                {totals.map(([f, label, kind]) => (
                  <tr key={f}>
                    <td>{label}</td>
                    <td className="text-right mono cell-strong">
                      {kind === 'rate' ? fmtRate(doc.totals[f]) : fmtMoney(doc.totals[f])}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="table-empty">No total on this document.</div>
          )}
        </Card>
      </div>

      <Card title="Parties" icon={Building2}>
        <div className="grid-2">
          <PartyBlock title="Supplier" party={doc.supplier} />
          <PartyBlock title="Customer" party={doc.customer} />
        </div>
      </Card>

      <Card
        title="Lines of the document"
        subtitle={comparable ? `${plural(rows.length, 'line')}, with their place in the matching` : undefined}
        padded={false}
      >
        {comparable ? (
          <LineTable rows={rows} ctx={ctx} showType={false} showStatus />
        ) : (
          <div className="table-empty">
            The lines are shown only when the documents were compared.
          </div>
        )}
      </Card>
    </div>
  );
}
