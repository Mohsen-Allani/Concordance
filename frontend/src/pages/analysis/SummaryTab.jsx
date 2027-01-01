import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  CircleSlash,
  ListChecks,
  ShieldCheck,
  XCircle,
} from 'lucide-react';

import { CHECK_STATUS, DOC, DOC_TYPES, l7Verdict, productStatus } from '../../lib/status.js';
import { fmtDate, plural } from '../../lib/format.js';
import { docByType, globalVerdict, productSummary, statusCounts } from '../../lib/comparison.js';

import { Card } from '../../components/ui/Card.jsx';
import Button from '../../components/ui/Button.jsx';
import { Badge, DocTag } from '../../components/ui/Badge.jsx';
import { ConfidenceMeter, KpiCard, StackBar } from '../../components/ui/Widgets.jsx';

const VERDICT_ICON = { ok: CheckCircle2, err: XCircle, warn: AlertTriangle, muted: CircleSlash };
const GAP_STATUSES = ['mismatch', 'missing', 'extra'];

function Party({ role, party }) {
  return (
    <div className="party">
      <div className="eyebrow">{role}</div>
      <div className="party-name">{party?.name || '—'}</div>
      <div className="party-details">
        {party?.taxId && (
          <span>
            Tax ID <span className="mono">{party.taxId}</span>
          </span>
        )}
        {party?.code && (
          <span>
            Code <span className="mono">{party.code}</span>
          </span>
        )}
        {party?.address && <span>{party.address}</span>}
      </div>
    </div>
  );
}

export default function SummaryTab({ ctx }) {
  const { analysis: a, comparison: c } = ctx;
  const verdict = globalVerdict(a);
  const VIcon = VERDICT_ICON[verdict.tone] || AlertTriangle;
  const docs = DOC_TYPES.map((t) => docByType(a, t)).filter(Boolean);
  const comparable = c && c.status !== 'impossible';

  const counts = statusCounts(c?.products);
  const gaps = (c?.products || []).filter((p) => GAP_STATUSES.includes(p.status));
  const ref = docByType(a, 'PO') || docs[0] || {};
  const headerChecks = c?.header || [];
  const warnings = headerChecks.filter((x) => x.status === 'warning').length;

  return (
    <div className="stack">
      <div className={`verdict verdict-${verdict.tone}`}>
        <VIcon size={26} />
        <div>
          <h2>{verdict.title}</h2>
          <p>{verdict.text}</p>
        </div>
        {comparable && (c.ambiguities || []).length > 0 && (
          <Button variant="primary" icon={ArrowRight} onClick={() => ctx.goTab('review')}>
            Settle the matches
          </Button>
        )}
      </div>

      {!comparable && (
        <Card title="Why there is no comparison" icon={AlertTriangle}>
          <ul className="bullet-list">
            {[...(a.errors || []), ...(c?.message ? [c.message] : [])].map((m) => (
              <li key={m}>{m}</li>
            ))}
            {!(a.errors || []).length && !c?.message && (
              <li>The PDF must hold a purchase order and at least one delivery note or invoice.</li>
            )}
          </ul>
        </Card>
      )}

      {comparable && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Products checked" value={c.totals.products} icon={ListChecks} />
            <KpiCard label="Match" value={c.totals.matches} tone="ok" icon={CheckCircle2} />
            <KpiCard
              label="Mismatches"
              value={c.totals.mismatches}
              tone={c.totals.mismatches ? 'err' : 'neutral'}
              icon={XCircle}
              hint="Quantity, price, missing, extra"
              onClick={c.totals.mismatches ? () => ctx.goTab('matching', { filter: 'mismatches' }) : undefined}
            />
            <KpiCard
              label="To settle"
              value={c.totals.ambiguous}
              tone={c.totals.ambiguous ? 'warn' : 'neutral'}
              icon={AlertTriangle}
              hint="Ambiguous matches"
              onClick={c.totals.ambiguous ? () => ctx.goTab('review') : undefined}
            />
          </div>

          <Card title="Results by product">
            <StackBar
              height={12}
              segments={Object.entries(counts).map(([k, v]) => ({
                key: k,
                value: v,
                label: productStatus(k).label,
                tone: productStatus(k).tone === 'err' ? (k === 'mismatch' ? 'err' : k === 'missing' ? 'err2' : 'err3') : productStatus(k).tone,
              }))}
            />
            <div className="legend legend-wrap">
              {Object.entries(counts)
                .filter(([, v]) => v > 0)
                .map(([k, v]) => (
                  <span key={k}>
                    <Badge tone={productStatus(k).tone}>{productStatus(k).label}</Badge>
                    <b className="mono">{v}</b>
                  </span>
                ))}
            </div>
          </Card>
        </>
      )}

      <div className="grid-2-1">
        <Card title="Parties" icon={Building2}>
          <div className="parties">
            <Party role="Supplier" party={ref.supplier} />
            <ArrowRight size={18} className="parties-arrow" />
            <Party role="Customer" party={ref.customer} />
          </div>
          <div className="parties-foot">
            Currency <b>{ref.currency || docs.map((d) => d.currency).find(Boolean) || '—'}</b> · amounts before tax
          </div>
        </Card>

        <Card
          title="Header checks"
          icon={ShieldCheck}
          subtitle={headerChecks.length ? (warnings ? `${plural(warnings, 'point')} to check` : 'Nothing wrong') : undefined}
          padded={false}
        >
          {headerChecks.length ? (
            <ul className="checks">
              {headerChecks.map((chk, i) => {
                const s = CHECK_STATUS[chk.status] || { label: chk.status, tone: 'muted' };
                return (
                  <li key={i} className={`check check-${s.tone}`}>
                    <Badge tone={s.tone}>{s.label}</Badge>
                    <div>
                      <strong>{chk.name.charAt(0).toUpperCase() + chk.name.slice(1)}</strong>
                      <span>{chk.message}</span>
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : (
            <div className="table-empty">No check available.</div>
          )}
        </Card>
      </div>

      <div className="doc-cards">
        {docs.map((d) => {
          const v = l7Verdict(d.verdict);
          const nb = c?.documents?.[d.type]?.lines ?? d.line_count;
          return (
            <button key={d.type} className="doc-card" onClick={() => ctx.goTab('documents', { doc: d.type })}>
              <div className="doc-card-head">
                <DocTag type={d.type} />
                <span className="doc-card-label">{DOC[d.type].label}</span>
                <Badge tone={v.tone} title={v.hint}>{v.label}</Badge>
              </div>
              <div className="doc-card-num mono">{d.number || 'no number'}</div>
              <div className="doc-card-meta">
                <span>{fmtDate(d.date)}</span>
                <span>{plural(nb ?? 0, 'line')}</span>
                <span>{d.is_scanned ? 'Scanned' : 'Native'}</span>
              </div>
              <div className="doc-card-conf">
                <span className="text-muted small">Confidence</span>
                <ConfidenceMeter value={d.confidence} />
              </div>
            </button>
          );
        })}
      </div>

      {comparable && (
        <div className="grid-2-1">
          <Card
            title="Main mismatches"
            subtitle={gaps.length ? plural(gaps.length, 'product') : undefined}
            padded={false}
            actions={
              gaps.length > 0 && (
                <button className="link" onClick={() => ctx.goTab('matching', { filter: 'mismatches' })}>
                  See all <ArrowRight size={14} />
                </button>
              )
            }
          >
            {gaps.length ? (
              <ul className="issues">
                {gaps.slice(0, 6).map((p) => {
                  const sum = productSummary(p);
                  return (
                    <li key={p.key}>
                      <Badge tone="err">{sum.title}</Badge>
                      <div>
                        <strong>
                          <span className="mono">{p.reference || '—'}</span> · {p.description || '—'}
                        </strong>
                        <span>{sum.details.join(' · ')}</span>
                      </div>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <div className="table-empty">No mismatch found.</div>
            )}
          </Card>

          <Card title="By pair of documents" padded={false}>
            <div className="table-scroll">
            <table className="table table-compact table-pairs">
              <thead>
                <tr>
                  <th>Pair</th>
                  <th className="text-right">Match</th>
                  <th className="text-right">Mism.</th>
                  <th className="text-right">Miss.</th>
                  <th className="text-right">Extra</th>
                  <th className="text-right">Amb.</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(c.summary || {}).map(([pair, s]) => (
                  <tr key={pair}>
                    <td className="nowrap">
                      {pair.split('↔').map((t, i) => (
                        <span key={t}>
                          {i > 0 && <span className="pair-arrow">↔</span>}
                          <DocTag type={t} size="sm" />
                        </span>
                      ))}
                    </td>
                    <td className="text-right mono text-ok">{s.match}</td>
                    <td className="text-right mono">{s['mismatch'] || '·'}</td>
                    <td className="text-right mono">{s.missing || '·'}</td>
                    <td className="text-right mono">{s.extra || '·'}</td>
                    <td className="text-right mono">{s.ambiguous || '·'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
