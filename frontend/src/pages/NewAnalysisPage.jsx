import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  FileText,
  Info,
  RotateCcw,
  UploadCloud,
} from 'lucide-react';

import { getJob, uploadAnalysis } from '../api/client.js';
import { useToast } from '../context/ToastContext.jsx';
import { fmtBytes } from '../lib/format.js';

import { PageHeader, Card } from '../components/ui/Card.jsx';
import Button from '../components/ui/Button.jsx';
import { Spinner } from '../components/ui/Feedback.jsx';

const MAX_BYTES = 20 * 1024 * 1024;
const JOB_KEY = 'concordance.job';

// The five steps reported by the backend (webapp/jobs.py).
const STEPS = [
  { title: 'Reading the document', text: 'Pages split and rendered, scans cleaned' },
  { title: 'Identifying the pages', text: 'Purchase order, delivery note or invoice' },
  { title: 'Extracting the data', text: 'Headers, product lines, totals' },
  { title: 'Checking the amounts', text: 'Does every document add up?' },
  { title: 'Comparing the documents', text: 'Line by line' },
];

/* Explains the errors of the model; the original message stays visible. */
function errorHint(msg = '') {
  if (msg.includes('429') || msg.includes('RESOURCE_EXHAUSTED')) {
    return "The Gemini quota of this model is used up. Wait for its reset, change GEMINI_MODEL in .env or turn on billing for the Google project.";
  }
  if (msg.includes('503') || msg.includes('UNAVAILABLE')) {
    return 'The Gemini model is overloaded for the moment. Try again in a few minutes or choose another model (GEMINI_MODEL).';
  }
  if (msg.includes('GEMINI_API_KEY')) return 'GEMINI_API_KEY is missing from the .env file.';
  return null;
}

function useElapsed(since) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!since) return undefined;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [since]);
  if (!since) return null;
  const s = Math.max(0, Math.floor((now - since) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export default function NewAnalysisPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const inputRef = useRef(null);

  // idle | uploading | running | done | failed
  const [phase, setPhase] = useState('idle');
  const [file, setFile] = useState(null);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [dragOver, setDragOver] = useState(false);
  const [startedAt, setStartedAt] = useState(null);
  const elapsed = useElapsed(phase === 'running' || phase === 'uploading' ? startedAt : null);

  /* Picks up a running analysis after a page change. */
  useEffect(() => {
    const saved = sessionStorage.getItem(JOB_KEY);
    if (!saved) return;
    try {
      const { id, name, size, started } = JSON.parse(saved);
      setFile({ name, size });
      setJob({ id, step: 0, detail: 'Checking the progress…' });
      setStartedAt(started);
      setPhase('running');
    } catch {
      sessionStorage.removeItem(JOB_KEY);
    }
  }, []);

  /* Asks the server for the progress. */
  useEffect(() => {
    if (phase !== 'running' || !job?.id) return undefined;
    let stop = false;
    let timer;
    const tick = async () => {
      try {
        const j = await getJob(job.id);
        if (stop) return;
        setJob(j);
        if (j.status === 'completed') {
          sessionStorage.removeItem(JOB_KEY);
          setPhase('done');
          if (j.out_of_scope) toast.error('Document out of scope, see the details');
          else toast.success('Analysis completed');
          if (j.analysis_id) setTimeout(() => navigate(`/app/analyses/${j.analysis_id}`), 900);
          return;
        }
        if (j.status === 'failed') {
          sessionStorage.removeItem(JOB_KEY);
          setError(j.error || 'The analysis failed');
          setPhase('failed');
          return;
        }
      } catch (e) {
        if (stop) return;
        // 404: the server restarted and its progress in memory is lost
        sessionStorage.removeItem(JOB_KEY);
        setError(e.status === 404 ? 'Progress lost (the server restarted). See the history.' : e.message);
        setPhase('failed');
        return;
      }
      timer = setTimeout(tick, 1500);
    };
    tick();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [phase, job?.id, navigate, toast]);

  const start = useCallback(
    async (f) => {
      if (!f) return;
      if (f.type !== 'application/pdf' && !f.name.toLowerCase().endsWith('.pdf')) {
        toast.error('Only a PDF document is accepted');
        return;
      }
      if (f.size > MAX_BYTES) {
        toast.error('File too large (20 MB maximum)');
        return;
      }
      setFile({ name: f.name, size: f.size });
      setError('');
      setPhase('uploading');
      const started = Date.now();
      setStartedAt(started);
      try {
        const res = await uploadAnalysis(f);
        sessionStorage.setItem(JOB_KEY, JSON.stringify({ id: res.job, name: f.name, size: f.size, started }));
        setJob({ id: res.job, step: 0, detail: 'Waiting…' });
        setPhase('running');
      } catch (e) {
        setError(e.message);
        setPhase('failed');
      }
    },
    [toast],
  );

  function reset() {
    sessionStorage.removeItem(JOB_KEY);
    setPhase('idle');
    setFile(null);
    setJob(null);
    setError('');
  }

  const current = job?.step || 0;
  const stepState = (i) => {
    const n = i + 1;
    if (phase === 'done' || n < current) return 'done';
    if (phase === 'failed' && n === Math.max(current, 1)) return 'failed';
    if (n === current || (current === 0 && n === 1 && phase !== 'failed')) return 'active';
    return 'pending';
  };
  const hint = errorHint(error);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Analyses"
        title="New analysis"
        subtitle="Upload one PDF with the purchase order and at least one delivery note or invoice."
      />

      <div className="grid-2-1">
        <div className="stack">
          {phase === 'idle' ? (
            <div
              className={`dropzone ${dragOver ? 'dropzone-over' : ''}`}
              onClick={() => inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                start(e.dataTransfer.files?.[0]);
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
            >
              <input
                ref={inputRef}
                type="file"
                accept="application/pdf"
                hidden
                onChange={(e) => {
                  start(e.target.files?.[0]);
                  e.target.value = '';
                }}
              />
              <span className="dropzone-icon">
                <UploadCloud size={28} />
              </span>
              <h3>Drop your PDF here</h3>
              <p>
                or <span className="link">browse your folders</span>
              </p>
              <span className="dropzone-hint">One PDF file · native or scanned · 20 MB maximum</span>
            </div>
          ) : (
            <Card
              title={phase === 'done' ? 'Analysis completed' : phase === 'failed' ? 'Analysis failed' : 'Analysis running'}
              actions={elapsed && <span className="elapsed">{elapsed}</span>}
            >
              <div className="filechip">
                <FileText size={18} />
                <div>
                  <strong>{file?.name}</strong>
                  <small>{fmtBytes(file?.size)}</small>
                </div>
              </div>

              <ol className="stepper">
                {STEPS.map((s, i) => {
                  const st = stepState(i);
                  return (
                    <li key={s.title} className={`step step-${st}`}>
                      <span className="step-marker">
                        {st === 'done' ? (
                          <Check size={14} />
                        ) : st === 'active' ? (
                          <Spinner size={14} />
                        ) : st === 'failed' ? (
                          <AlertTriangle size={14} />
                        ) : (
                          i + 1
                        )}
                      </span>
                      <div className="step-body">
                        <strong>{s.title}</strong>
                        <span>{st === 'active' && job?.detail ? job.detail : s.text}</span>
                      </div>
                    </li>
                  );
                })}
              </ol>

              {phase === 'failed' && (
                <div className="alert alert-err">
                  <AlertTriangle size={18} />
                  <div>
                    <strong>The analysis failed</strong>
                    {hint && <p className="alert-hint">{hint}</p>}
                    <details>
                      <summary>Technical message</summary>
                      <code className="alert-code">{error}</code>
                    </details>
                  </div>
                </div>
              )}

              <div className="card-footer-actions">
                {phase === 'failed' && (
                  <Button icon={RotateCcw} onClick={reset}>
                    Upload another file
                  </Button>
                )}
                {phase === 'done' && job?.analysis_id && (
                  <Button variant="primary" icon={ArrowRight} onClick={() => navigate(`/app/analyses/${job.analysis_id}`)}>
                    See the result
                  </Button>
                )}
                {(phase === 'running' || phase === 'uploading') && (
                  <span className="text-muted small">
                    You can leave this page: the analysis goes on on the server.
                  </span>
                )}
              </div>
            </Card>
          )}
        </div>

        <Card title="Before you upload" icon={Info}>
          <ul className="checklist">
            <li>
              <Check size={15} />
              <span><b>A purchase order</b> is required: everything is compared with it.</span>
            </li>
            <li>
              <Check size={15} />
              <span>At least <b>one delivery note or invoice</b> in the same PDF.</span>
            </li>
            <li>
              <Check size={15} />
              <span>Scanned pages are straightened and cleaned automatically.</span>
            </li>
            <li>
              <Check size={15} />
              <span>A page that is not recognised puts the analysis <b>out of scope</b>.</span>
            </li>
          </ul>
          <div className="note">
            Usually 1 to 3 minutes, depending on the number of pages: the model is called
            once per page and once per document.
          </div>
        </Card>
      </div>
    </div>
  );
}
