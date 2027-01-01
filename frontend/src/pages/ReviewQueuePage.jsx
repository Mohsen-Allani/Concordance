import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2, ClipboardCheck } from 'lucide-react';

import { listAnalyses } from '../api/client.js';
import { useAsync } from '../lib/useAsync.js';
import { fmtDateTime, fmtRelative, plural } from '../lib/format.js';

import { PageHeader, Card } from '../components/ui/Card.jsx';
import Button from '../components/ui/Button.jsx';
import { Badge, DocSet } from '../components/ui/Badge.jsx';
import { ConfidenceMeter } from '../components/ui/Widgets.jsx';
import { EmptyState, ErrorState, LoadingBlock } from '../components/ui/Feedback.jsx';

export default function ReviewQueuePage() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useAsync(() => listAnalyses(), []);

  // The oldest first: they have waited the longest.
  const queue = useMemo(
    () =>
      (data || [])
        .filter((a) => a.status === 'needs_review')
        .sort((a, b) => new Date(a.date) - new Date(b.date)),
    [data],
  );

  return (
    <div className="page">
      <PageHeader
        eyebrow="Analyses"
        title="Review queue"
        subtitle="Analyses where a match or an arithmetic check waits for a human decision."
      />

      <Card padded={false}>
        {error ? (
          <div className="card-body"><ErrorState error={error} onRetry={reload} /></div>
        ) : loading && !data ? (
          <LoadingBlock />
        ) : !queue.length ? (
          <EmptyState
            icon={CheckCircle2}
            title="No analysis waiting"
            text="Every analysis is settled."
          />
        ) : (
          <table className="table table-hover">
            <thead>
              <tr>
                <th className="col-id">No.</th>
                <th>File</th>
                <th>Documents</th>
                <th>Uploaded</th>
                <th>To settle</th>
                <th>Mismatches</th>
                <th>Confidence</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {queue.map((a) => (
                <tr key={a.id} onClick={() => navigate(`/app/analyses/${a.id}?tab=review`)}>
                  <td className="mono text-muted">#{a.id}</td>
                  <td className="cell-strong cell-ellipsis" title={a.file}>{a.file}</td>
                  <td><DocSet types={a.documents} /></td>
                  <td className="text-muted nowrap" title={fmtDateTime(a.date)}>{fmtRelative(a.date)}</td>
                  <td>
                    {a.totals?.ambiguous ? (
                      <Badge tone="warn">{plural(a.totals.ambiguous, 'match', 'matches')}</Badge>
                    ) : (
                      <Badge tone="warn">Arithmetic check</Badge>
                    )}
                  </td>
                  <td className="mono">{a.totals?.mismatches ?? '—'}</td>
                  <td><ConfidenceMeter value={a.confidence} compact /></td>
                  <td className="text-right">
                    <Button size="sm" variant="ghost" icon={ArrowRight}>
                      Open
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <div className="note note-inline">
        <ClipboardCheck size={16} />
        An analysis needs a review when a match is ambiguous or when the amounts of a
        document do not add up. The engine replays the comparison with your decisions:
        nothing is edited by hand in the result.
      </div>
    </div>
  );
}
