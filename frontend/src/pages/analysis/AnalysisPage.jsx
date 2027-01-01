import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  ClipboardCheck,
  Coins,
  Download,
  FileText,
  GitCompareArrows,
  LayoutGrid,
  RefreshCw,
  Undo2,
} from 'lucide-react';

import { downloadReport, getAnalysis, saveRevisions } from '../../api/client.js';
import { useAsync } from '../../lib/useAsync.js';
import { useToast } from '../../context/ToastContext.jsx';
import { fmtDateTime } from '../../lib/format.js';
import { DOC_TYPES } from '../../lib/status.js';
import { replay, touchedLines } from '../../lib/revisions.js';

import Button from '../../components/ui/Button.jsx';
import Tabs from '../../components/ui/Tabs.jsx';
import { AnalysisStatusBadge, DocSet } from '../../components/ui/Badge.jsx';
import { ConfidenceMeter } from '../../components/ui/Widgets.jsx';
import { ErrorState, LoadingBlock, Spinner } from '../../components/ui/Feedback.jsx';

import { CorrectionModal } from './shared.jsx';
import SummaryTab from './SummaryTab.jsx';
import MatchingTab from './MatchingTab.jsx';
import AmountsTab from './AmountsTab.jsx';
import DocumentsTab from './DocumentsTab.jsx';
import ReviewTab from './ReviewTab.jsx';

export default function AnalysisPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') || 'summary';
  const setTab = useCallback(
    (k, extra = {}) => setParams({ tab: k, ...extra }, { replace: true }),
    [setParams],
  );

  const { data: analysis, error, loading, reload, setData } = useAsync(() => getAnalysis(id), [id]);

  const [ops, setOps] = useState([]);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [correction, setCorrection] = useState(null);

  useEffect(() => {
    setOps([]);
  }, [id]);

  // Warns before unsaved changes are lost.
  useEffect(() => {
    if (!ops.length) return undefined;
    const warn = (e) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [ops.length]);

  const addOp = useCallback(
    (op) => {
      setOps((o) => [...o, { ...op, id: `${Date.now()}-${Math.random()}` }]);
      toast.success('Change added. Save to recalculate');
    },
    [toast],
  );
  const removeOp = useCallback((opId) => setOps((o) => o.filter((x) => x.id !== opId)), []);

  const revState = useMemo(() => (analysis ? replay(analysis, ops) : null), [analysis, ops]);
  const touched = useMemo(() => touchedLines(ops), [ops]);

  async function apply(message) {
    setSaving(true);
    try {
      const updated = await saveRevisions(analysis.id, revState);
      setData(updated);
      setOps([]);
      toast.success(message);
    } catch (e) {
      toast.error(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function onDownload() {
    setDownloading(true);
    try {
      await downloadReport(analysis.id, analysis.file);
      toast.success('PDF report downloaded');
    } catch (e) {
      toast.error(e.message);
    } finally {
      setDownloading(false);
    }
  }

  if (error) {
    return (
      <div className="page">
        <ErrorState error={error} onRetry={reload} />
      </div>
    );
  }
  if (loading && !analysis) return <LoadingBlock label="Loading the analysis…" />;

  const c = analysis.comparison;
  const comparable = c && c.status !== 'impossible';
  const ambiguities = (c?.ambiguities || []).length;
  const toReview = (analysis.document_details || []).filter((d) => d.verdict === 'review').length;
  const ctx = {
    analysis,
    comparison: c,
    ops,
    addOp,
    removeOp,
    touched,
    savedCorrections: analysis.revisions?.corrections || {},
    openCorrection: setCorrection,
    goTab: setTab,
  };

  const tabs = [
    { key: 'summary', label: 'Summary', icon: LayoutGrid },
    { key: 'matching', label: 'Matching', icon: GitCompareArrows, count: c?.totals?.products, disabled: !comparable },
    { key: 'amounts', label: 'Amounts', icon: Coins, disabled: !comparable },
    { key: 'documents', label: 'Documents', icon: FileText, count: (analysis.document_details || []).length || undefined },
    {
      key: 'review', label: 'Review',
      icon: ClipboardCheck,
      count: ambiguities + toReview + ops.length || undefined,
      countTone: ambiguities || toReview ? 'warn' : ops.length ? 'edit' : undefined,
      disabled: !comparable,
    },
  ];
  const activeTab = tabs.find((t) => t.key === tab && !t.disabled) ? tab : 'summary';

  return (
    <div className="page page-analysis">
      <div className="analysis-head">
        <button className="back-link" onClick={() => navigate('/app/analyses')}>
          <ArrowLeft size={15} /> History
        </button>
        <div className="analysis-title-row">
          <div className="analysis-title">
            <h1 title={analysis.file}>{analysis.file}</h1>
            <div className="analysis-meta">
              <span className="mono">#{analysis.id}</span>
              <span>{fmtDateTime(analysis.date)}</span>
              <span>{analysis.pages ?? '?'} page{analysis.pages > 1 ? 's' : ''}</span>
              <DocSet types={DOC_TYPES.filter((t) => (analysis.documents || []).includes(t))} />
              <AnalysisStatusBadge analysis={analysis} />
              <span className="meta-conf">
                Confidence <ConfidenceMeter value={analysis.confidence} compact />
              </span>
            </div>
          </div>
          <div className="page-actions">
            {comparable && (
              <Button
                icon={RefreshCw}
                loading={saving && !ops.length}
                onClick={() => apply('Comparison replayed')}
                title={
                  ops.length
                    ? 'Save or cancel the pending changes first'
                    : 'Replays the checks and the comparison without calling the model'
                }
                disabled={saving || ops.length > 0}
              >
                Replay
              </Button>
            )}
            {analysis.report && (
              <Button variant="primary" icon={Download} loading={downloading} onClick={onDownload}>
                PDF report
              </Button>
            )}
          </div>
        </div>
        <Tabs tabs={tabs} value={activeTab} onChange={(k) => setTab(k)} />
      </div>

      <div className="analysis-body">
        {activeTab === 'summary' && <SummaryTab ctx={ctx} />}
        {activeTab === 'matching' && <MatchingTab ctx={ctx} />}
        {activeTab === 'amounts' && <AmountsTab ctx={ctx} />}
        {activeTab === 'documents' && <DocumentsTab ctx={ctx} />}
        {activeTab === 'review' && <ReviewTab ctx={ctx} />}
      </div>

      {ops.length > 0 && (
        <div className="applybar">
          <div className="applybar-msg">
            <span className="applybar-count">{ops.length}</span>
            pending change{ops.length > 1 ? 's' : ''}
            {activeTab !== 'review' && (
              <button className="link" onClick={() => setTab('review')}>
                See the details
              </button>
            )}
          </div>
          <div className="applybar-actions">
            <Button icon={Undo2} onClick={() => setOps([])} disabled={saving}>
              Cancel all
            </Button>
            <Button
              variant="primary"
              icon={RefreshCw}
              loading={saving}
              onClick={() => apply('Comparison and PDF report updated')}
            >
              Save and recalculate
            </Button>
          </div>
        </div>
      )}

      {saving && (
        <div className="overlay">
          <div className="overlay-box">
            <Spinner size={22} />
            <span>Replaying the comparison with your decisions…</span>
          </div>
        </div>
      )}

      <CorrectionModal
        target={correction}
        onClose={() => setCorrection(null)}
        onSubmit={(fields) => {
          addOp({ kind: 'correct', doc: correction.type, origin: correction.origin, fields });
          setCorrection(null);
        }}
      />
    </div>
  );
}
