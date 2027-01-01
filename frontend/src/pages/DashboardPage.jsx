import { useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileStack,
  Plus,
  TrendingUp,
} from 'lucide-react';

import { getStats, listAnalyses } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useAsync } from '../lib/useAsync.js';
import { analysisStatus } from '../lib/status.js';
import { fmtDateTime, fmtRelative, plural } from '../lib/format.js';

import { Card } from '../components/ui/Card.jsx';
import Button from '../components/ui/Button.jsx';
import { AnalysisStatusBadge, DocSet } from '../components/ui/Badge.jsx';
import { KpiCard, StackBar, ConfidenceMeter } from '../components/ui/Widgets.jsx';
import { EmptyState, ErrorState, LoadingBlock } from '../components/ui/Feedback.jsx';
import ActivityChart from '../components/charts/ActivityChart.jsx';

const DIST = [
  { key: 'ok', label: 'Match', tone: 'ok' },
  { key: 'gaps', label: 'With mismatches', tone: 'err' },
  { key: 'review', label: 'To review', tone: 'warn' },
  { key: 'scope', label: 'Out of scope', tone: 'muted' },
];

function greeting() {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning'; return h < 18 ? 'Good afternoon' : 'Good evening';
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const stats = useAsync(() => getStats(), []);
  const list = useAsync(() => listAnalyses(), []);

  const distribution = useMemo(() => {
    const counts = { ok: 0, gaps: 0, review: 0, scope: 0 };
    for (const a of list.data || []) {
      const k = analysisStatus(a).key;
      if (k in counts) counts[k] += 1;
    }
    return DIST.map((d) => ({ ...d, value: counts[d.key] }));
  }, [list.data]);

  const queue = useMemo(
    () => (list.data || []).filter((a) => a.status === 'needs_review').slice(0, 5),
    [list.data],
  );

  const s = stats.data;

  return (
    <div className="page">
      <section className="welcome">
        <div>
          <div className="eyebrow">Dashboard</div>
          <h1>{greeting()}{user?.name ? `, ${user.name.split(/\s+/)[0]}` : ''}</h1>
          <p>
            {s?.to_review
              ? `${plural(s.to_review, 'analysis', 'analyses')} waiting for your decision.`
              : 'Follow the checks between your orders, deliveries and invoices.'}
          </p>
        </div>
        <div className="welcome-actions">
          {s?.to_review > 0 && (
            <Button icon={ClipboardCheck} onClick={() => navigate('/app/reviews')}>
              Open the reviews
            </Button>
          )}
          <Button variant="primary" icon={Plus} onClick={() => navigate('/app/analyses/new')}>
            New analysis
          </Button>
        </div>
      </section>

      {stats.error ? (
        <ErrorState error={stats.error} onRetry={stats.reload} />
      ) : !s ? (
        <LoadingBlock />
      ) : (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Analyses done"
              value={s.total}
              icon={FileStack}
              hint={
                <>
                  <b className="text-ok">+{s.this_week}</b> this week
                </>
              }
            />
            <KpiCard
              label="Waiting for review"
              value={s.to_review}
              tone={s.to_review ? 'warn' : 'neutral'}
              icon={ClipboardCheck}
              hint="Matches or amounts to check"
              onClick={() => navigate('/app/reviews')}
            />
            <KpiCard
              label="Match rate"
              value={s.match_rate ?? '—'}
              unit={s.match_rate === null ? '' : '%'}
              tone="ok"
              icon={CheckCircle2}
              hint={`${s.matches} of ${s.products} products match`}
            />
            <KpiCard
              label="Mismatches this month"
              value={s.month_mismatches}
              tone={s.month_mismatches ? 'err' : 'neutral'}
              icon={AlertTriangle}
              hint={
                <>
                  <b>{s.month_price_mismatches}</b> on the price
                </>
              }
            />
          </div>

          <div className="grid-2-1">
            <Card
              title="Activity of the last 8 weeks"
              icon={TrendingUp}
              actions={
                <div className="legend">
                  <span><i className="legend-a" />Analyses</span>
                  <span><i className="legend-b" />With mismatches</span>
                </div>
              }
            >
              <ActivityChart weeks={s.activity} />
            </Card>

            <Card title="Results of the analyses" subtitle={`${plural((list.data || []).length, 'analysis', 'analyses')} saved`}>
              <StackBar segments={distribution} height={12} />
              <ul className="dist-list">
                {distribution.map((d) => (
                  <li key={d.key}>
                    <span className={`dist-dot seg-${d.tone}`} />
                    <span className="dist-label">{d.label}</span>
                    <span className="dist-value">{d.value}</span>
                  </li>
                ))}
              </ul>
            </Card>
          </div>

          <div className="grid-2-1">
            <Card
              title="Latest analyses"
              padded={false}
              actions={
                <Link to="/app/analyses" className="link">
                  Whole history <ArrowRight size={14} />
                </Link>
              }
            >
              {s.recent.length ? (
                <table className="table table-hover">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Documents</th>
                      <th>Date</th>
                      <th>Confidence</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.recent.map((a) => (
                      <tr key={a.id} onClick={() => navigate(`/app/analyses/${a.id}`)}>
                        <td className="cell-strong cell-ellipsis">{a.file}</td>
                        <td><DocSet types={a.documents} /></td>
                        <td className="text-muted">{fmtDateTime(a.date)}</td>
                        <td><ConfidenceMeter value={a.confidence} compact /></td>
                        <td><AnalysisStatusBadge analysis={a} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <EmptyState
                  title="No analysis yet"
                  text="Upload a first PDF to start a check."
                  action={
                    <Button variant="primary" icon={Plus} onClick={() => navigate('/app/analyses/new')}>
                      New analysis
                    </Button>
                  }
                />
              )}
            </Card>

            <Card
              title="Review queue"
              subtitle="Analyses waiting for a decision"
              padded={false}
              actions={
                <Link to="/app/reviews" className="link">
                  See all <ArrowRight size={14} />
                </Link>
              }
            >
              {queue.length ? (
                <ul className="queue">
                  {queue.map((a) => (
                    <li key={a.id} onClick={() => navigate(`/app/analyses/${a.id}?tab=review`)}>
                      <div>
                        <strong className="cell-ellipsis">{a.file}</strong>
                        <small>{fmtRelative(a.date)} · {a.totals?.ambiguous ?? 0} to settle</small>
                      </div>
                      <ArrowRight size={15} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState icon={CheckCircle2} title="Nothing to review" text="Every analysis is settled." />
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
