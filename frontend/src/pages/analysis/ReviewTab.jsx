import { useMemo } from 'react';
import { CheckCircle2, FileWarning, GitMerge, History, ListTodo, Trash2, Unlink } from 'lucide-react';

import { DOC, DOC_TYPES, l7Verdict } from '../../lib/status.js';
import { fmtMoney, fmtQty } from '../../lib/format.js';
import { docByType, lineNo, looseItems, originsOf } from '../../lib/comparison.js';
import { describeOp, describeSaved } from '../../lib/revisions.js';

import { Card } from '../../components/ui/Card.jsx';
import Button from '../../components/ui/Button.jsx';
import { Badge, DocTag } from '../../components/ui/Badge.jsx';
import { EmptyState } from '../../components/ui/Feedback.jsx';
import { CandidateList } from './MatchingTab.jsx';
import { LineActions, LineTable } from './shared.jsx';

/* For a PO line without a match: choose a free line of the DN or the invoice. */
function AttachToPo({ poOrigin, loose, ctx }) {
  const targets = loose.filter((it) => it.type !== 'PO');
  if (!targets.length) return <span className="text-muted small">No free line</span>;
  return (
    <select
      className="select select-sm"
      value=""
      onChange={(e) => {
        const it = targets.find((x) => x.key === e.target.value);
        if (it) ctx.addOp({ kind: 'assign', doc: it.type, srcs: it.origins, po: poOrigin });
      }}
    >
      <option value="">Choose a line…</option>
      {targets.map((it) => (
        <option key={it.key} value={it.key}>
          {DOC[it.type].tag} line {it.origins.map(lineNo).join('+')}: {it.line.reference || 'no ref.'} · {(it.line.description || '').slice(0, 50)}
        </option>
      ))}
    </select>
  );
}

export default function ReviewTab({ ctx }) {
  const { analysis: a, comparison: c, ops } = ctx;
  const ambiguities = (c.ambiguities || []).filter((x) => x.pair.startsWith('PO↔'));
  const residual = (c.ambiguities || []).filter((x) => !x.pair.startsWith('PO↔'));
  const loose = useMemo(() => looseItems(c), [c]);
  const saved = describeSaved(a.revisions);
  const docsToCheck = DOC_TYPES.map((t) => docByType(a, t)).filter((d) => d && d.verdict === 'review');

  const looseRows = loose.map((it) => ({
    key: it.key,
    type: it.type,
    origins: it.origins,
    line: it.line,
    status: (
      <Badge tone={it.tone}>{it.reason}</Badge>
    ),
    actions:
      it.type === 'PO' ? (
        <AttachToPo poOrigin={it.origins[0]} loose={loose} ctx={ctx} />
      ) : (
        <LineActions
          type={it.type}
          origins={it.origins}
          line={it.line}
          ctx={ctx}
          canDetach={it.tone !== 'edit'}
          suggested={it.suggestedPo}
        />
      ),
  }));

  const nothingToDo = !ambiguities.length && !loose.length && !docsToCheck.length;

  return (
    <div className="stack">
      <div className="note note-inline">
        <GitMerge size={16} />
        Your decisions never edit the result directly. When you save, the engine checks and
        matches everything again with them.
      </div>

      {nothingToDo && !ops.length && (
        <Card>
          <EmptyState icon={CheckCircle2} title="Nothing to settle" text="No ambiguity and no unmatched line in this analysis." />
        </Card>
      )}

      {ambiguities.length > 0 && (
        <Card
          title="Matches to settle"
          subtitle="Several lines can correspond to the same line of the purchase order: the engine does not guess."
          icon={ListTodo}
        >
          <div className="stack-sm">
            {ambiguities.map((amb) => {
              const type = amb.pair.split('↔')[1];
              const poOrigin = originsOf(amb)[0];
              const ref = amb.reference_line || {};
              return (
                <div key={`${amb.pair}-${amb.reference_index}`} className="amb">
                  <div className="amb-head">
                    <DocTag type="PO" size="sm" />
                    <span className="mono">line {lineNo(poOrigin)}</span>
                    <strong>{ref.reference || amb.reference}</strong>
                    <span className="amb-description">{ref.description}</span>
                    <span className="amb-figures mono">
                      {fmtQty(ref.quantity)} {ref.unit || ''} at {fmtMoney(ref.unitPrice)}
                    </span>
                    <span className="amb-to">
                      → <DocTag type={type} size="sm" />
                    </span>
                  </div>
                  <p className="amb-reason">{amb.reason}</p>
                  <CandidateList candidates={amb.candidates || []} type={type} poOrigin={poOrigin} ctx={ctx} />
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {residual.length > 0 && (
        <Card title="Ambiguities outside the order" subtitle="Between lines absent from the PO (DN ↔ Invoice): for information only." >
          <ul className="bullet-list">
            {residual.map((amb, i) => (
              <li key={i}>
                {amb.pair}, "{amb.reference}": {amb.reason} ({(amb.candidates || []).length} candidates)
              </li>
            ))}
          </ul>
        </Card>
      )}

      {loose.length > 0 && (
        <Card
          title="Unmatched lines"
          subtitle="Assign a delivered or invoiced line to the right line of the purchase order, or detach it if it does not belong there."
          icon={Unlink}
          padded={false}
        >
          <LineTable rows={looseRows} ctx={ctx} showStatus />
        </Card>
      )}

      {docsToCheck.length > 0 && (
        <Card title="Documents to check" subtitle="The amounts do not add up: a value may have been read wrongly." icon={FileWarning}>
          <ul className="doc-checks">
            {docsToCheck.map((d) => (
              <li key={d.type}>
                <DocTag type={d.type} size="sm" />
                <strong>{DOC[d.type].label}</strong>
                <span className="mono">{d.number || '—'}</span>
                <Badge tone={l7Verdict(d.verdict).tone}>{l7Verdict(d.verdict).label}</Badge>
                <button className="link" onClick={() => ctx.goTab('documents', { doc: d.type })}>
                  Check the lines
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="grid-2">
        <Card title="Pending changes" subtitle={ops.length ? 'Applied when you save' : undefined} icon={ListTodo} padded={false}>
          {ops.length ? (
            <ul className="journal">
              {ops.map((op) => (
                <li key={op.id}>
                  <Badge tone="edit" dot={false}>
                    {op.kind === 'assign' ? 'Assigned' : op.kind === 'detach' ? 'Detached' : 'Corrected'}
                  </Badge>
                  <span>{describeOp(op)}</span>
                  <Button size="xs" variant="ghost" icon={Trash2} title="Remove" onClick={() => ctx.removeOp(op.id)} />
                </li>
              ))}
            </ul>
          ) : (
            <div className="table-empty">No pending change.</div>
          )}
        </Card>

        <Card title="Saved revisions" subtitle="Audit trail of this analysis" icon={History} padded={false}>
          {saved.length ? (
            <ul className="journal">
              {saved.map((s, i) => (
                <li key={i}>
                  <Badge tone="muted" dot={false}>
                    {s.kind === 'assign' ? 'Assigned' : s.kind === 'detach' ? 'Detached' : 'Corrected'}
                  </Badge>
                  <span>{s.text}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="table-empty">No revision saved.</div>
          )}
        </Card>
      </div>
    </div>
  );
}
