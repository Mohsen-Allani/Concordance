/* Pictures of the home page, drawn in HTML, CSS and SVG. The data is the invented scenario
 * of the tests (tests/data.py). */
import {
  AlertTriangle,
  Check,
  Clock,
  FileQuestion,
  HelpCircle,
  ScanLine,
  X,
} from 'lucide-react';

const TAG = { PO: 'po', DN: 'dn', INV: 'inv' };
const LABEL = { PO: 'Purchase order', DN: 'Delivery note', INV: 'Invoice' };

/* ------------------------------------------------------- paper document */
export function DocPaper({ type, number, rows, total, className = '', style }) {
  return (
    <div className={`paper paper-${TAG[type]} ${className}`} style={style}>
      <div className="paper-head">
        <span className={`doctag doctag-${TAG[type]} doctag-sm`}>{type}</span>
        <span className="paper-title">{LABEL[type]}</span>
      </div>
      <div className="paper-num">No. {number}</div>
      <div className="paper-rows">
        {rows.map((r, i) => (
          <div key={i} className={`paper-row ${r.flag ? `paper-row-${r.flag}` : ''}`}>
            <span className="paper-ref">{r.ref}</span>
            <span className="paper-bar" style={{ width: r.w || '60%' }} />
            <span className="paper-val">{r.val}</span>
          </div>
        ))}
      </div>
      {total && (
        <div className="paper-total">
          <span>Subtotal</span>
          <b>{total}</b>
        </div>
      )}
    </div>
  );
}

/* ----------------------------------------------------- report card */
const REPORT_ROWS = [
  { ref: 'BOLT-1240', des: 'Hex bolt M12x40', tone: 'ok', label: 'Match', icon: Check },
  { ref: '2110160', des: 'Brass padlock 60 mm', tone: 'err', label: 'Price +0.600', icon: X },
  { ref: '2110160', des: 'Delivered: 20 of 24', tone: 'err', label: 'Quantity −4', icon: X },
  { ref: 'CT-14', des: 'Copper tube D14', tone: 'warn', label: 'Not delivered', icon: AlertTriangle },
];

export function ReportCard({ compact = false }) {
  return (
    <div className={`report ${compact ? 'report-compact' : ''}`}>
      <div className="report-head">
        <div>
          <span className="report-kicker">Comparison report</span>
          <strong>PO 2214 · DN L-4471 · INV F2026-412</strong>
        </div>
        <span className="report-score">
          <span>Confidence</span>
          <b>97%</b>
        </span>
      </div>
      <div className="report-tally">
        <span className="tally tally-ok"><b>1</b> match</span>
        <span className="tally tally-err"><b>1</b> mismatch</span>
        <span className="tally tally-warn"><b>1</b> missing</span>
      </div>
      <ul className="report-rows">
        {REPORT_ROWS.slice(0, compact ? 3 : 4).map((r, i) => (
          <li key={i}>
            <span className={`report-ico report-ico-${r.tone}`}>
              <r.icon size={12} strokeWidth={3} />
            </span>
            <span className="report-ref">{r.ref}</span>
            <span className="report-des">{r.des}</span>
            <span className={`report-badge report-badge-${r.tone}`}>{r.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* --------------------------------------------------------- hero picture */
export function HeroVisual() {
  return (
    <div className="hero-visual" aria-hidden>
      <div className="hero-glow" />
      <div className="hero-papers">
        <DocPaper
          type="PO"
          number="2214"
          className="hero-paper hp-1"
          rows={[
            { ref: 'BOLT-1240', val: '200', w: '55%' },
            { ref: '2110160', val: '24', w: '70%' },
            { ref: 'CT-14', val: '6', w: '45%' },
          ]}
          total="432.400"
        />
        <DocPaper
          type="DN"
          number="L-4471"
          className="hero-paper hp-2"
          rows={[
            { ref: 'BOLT-1240', val: '200', w: '50%' },
            { ref: '2110160', val: '20', w: '62%', flag: 'err' },
          ]}
        />
        <DocPaper
          type="INV"
          number="F2026-412"
          className="hero-paper hp-3"
          rows={[
            { ref: 'BOLT-1240', val: '0.185', w: '52%' },
            { ref: '2110160', val: '12.500', w: '66%', flag: 'err' },
          ]}
          total="337.000"
        />
      </div>

      <svg className="hero-links" viewBox="0 0 200 300" preserveAspectRatio="none">
        <path d="M0 50 C 100 50, 90 150, 200 150" />
        <path d="M0 150 C 100 150, 100 150, 200 150" />
        <path d="M0 250 C 100 250, 90 150, 200 150" />
      </svg>

      <div className="hero-report">
        <ReportCard />
      </div>

      <div className="hero-float hf-1">
        <span className="hf-dot hf-dot-err" />
        Price mismatch found
        <b>+0.600 TND each</b>
      </div>
      <div className="hero-float hf-2">
        <ScanLine size={14} />
        Scan straightened and cleaned
      </div>
    </div>
  );
}

/* --------------------------------------------- picture of the problem */
export function ProblemVisual() {
  return (
    <div className="problem-visual" aria-hidden>
      <DocPaper
        type="PO"
        number="2214"
        className="pv-paper pv-1"
        rows={[
          { ref: 'Ref. 2110160', val: '24 × 11.900', w: '40%', flag: 'mark' },
          { ref: 'CT-14', val: '6 × 18.300', w: '55%' },
        ]}
      />
      <DocPaper
        type="DN"
        number="L-4471"
        className="pv-paper pv-2"
        rows={[
          { ref: 'PADLOCK 60MM', val: '20', w: '35%', flag: 'err' },
          { ref: 'BOLT M12x40', val: '200', w: '45%' },
        ]}
      />
      <DocPaper
        type="INV"
        number="F2026-412"
        className="pv-paper pv-3 pv-scan"
        rows={[
          { ref: 'supp. 2110160', val: '24 × 12.500', w: '38%', flag: 'err' },
          { ref: 'HEX BOLT GALV', val: '200 × 0.185', w: '50%' },
        ]}
      />
      <span className="pv-neq pv-neq-1">≠</span>
      <span className="pv-neq pv-neq-2">≠</span>
      <div className="pv-note pv-note-1">
        <FileQuestion size={15} /> "supp", "vendor", "supplier"?
      </div>
      <div className="pv-note pv-note-2">
        <Clock size={15} /> Checked line by line, by hand
      </div>
      <div className="pv-note pv-note-3">
        <HelpCircle size={15} /> Delivered 20, invoiced 24?
      </div>
    </div>
  );
}

/* ----------------------------------------------- preview of the application */
const PREVIEW_ROWS = [
  { tone: 'ok', label: 'Match', ref: 'BOLT-1240', des: 'HEX BOLT GALV CL 8.8 M12x40', q: ['200', '200', '200'], note: 'Quantities and prices agree' },
  { tone: 'err', label: 'Mismatch', ref: '2110160', des: 'BLOCUS BRASS PADLOCK 60 MM', q: ['24', '20', '24'], note: 'DN: 20 of 24 · INV: +0.600 per unit' },
  { tone: 'err', label: 'Missing', ref: 'CT-14', des: 'COPPER TUBE D14 4 M BAR', q: ['6', '·', '·'], note: 'Not delivered · Not invoiced' },
];

export function AppPreview() {
  return (
    <div className="preview" aria-hidden>
      <div className="preview-bar">
        <span className="preview-dots">
          <i />
          <i />
          <i />
        </span>
        <span className="preview-url">concordance · analyses · no. 12</span>
      </div>
      <div className="preview-body">
        <div className="preview-title">
          <div>
            <small>PO-2214_hardware.pdf</small>
            <strong>2 mismatches found</strong>
          </div>
          <span className="preview-btn">PDF report</span>
        </div>
        <div className="preview-kpis">
          <div><small>Products</small><b>3</b></div>
          <div className="pk-ok"><small>Match</small><b>1</b></div>
          <div className="pk-err"><small>Mismatches</small><b>2</b></div>
          <div className="pk-warn"><small>To settle</small><b>0</b></div>
        </div>
        <div className="preview-tabs">
          <span>Summary</span>
          <span className="on">Matching</span>
          <span>Amounts</span>
          <span>Documents</span>
          <span>Review</span>
        </div>
        <div className="preview-table">
          <div className="preview-tr preview-th">
            <span>Status</span>
            <span>Reference</span>
            <span>Description</span>
            <span>PO</span>
            <span>DN</span>
            <span>INV</span>
            <span>Finding</span>
          </div>
          {PREVIEW_ROWS.map((r) => (
            <div key={r.ref} className={`preview-tr preview-tr-${r.tone}`}>
              <span><i className={`preview-badge pb-${r.tone}`}>{r.label}</i></span>
              <span className="mono">{r.ref}</span>
              <span className="preview-des">{r.des}</span>
              {r.q.map((v, i) => (
                <span key={i} className={`mono ${r.tone === 'err' && v !== r.q[0] ? 'preview-bad' : ''}`}>{v}</span>
              ))}
              <span className="preview-note">{r.note}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
