import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowDown,
  ArrowRight,
  BadgeCheck,
  Brain,
  Calculator,
  Clock,
  Cpu,
  Database,
  Eye,
  FileCheck2,
  FileStack,
  FileText,
  Fingerprint,
  GitCompareArrows,
  Hand,
  Layers,
  ListChecks,
  RefreshCcw,
  Ruler,
  ScanLine,
  Scale,
  ShieldAlert,
  Shuffle,
  Sparkles,
  UserCheck,
  Wand2,
} from 'lucide-react';

import { useAuth } from '../../context/AuthContext.jsx';
import Logo from '../../components/brand/Logo.jsx';
import { AppPreview, HeroVisual, ProblemVisual } from './Illustrations.jsx';
import { useReveal } from './useReveal.js';

const SECTIONS = [
  { id: 'problem', label: 'Problem' },
  { id: 'solution', label: 'Solution' },
  { id: 'how-it-works', label: 'How it works' },
  { id: 'results', label: 'Results' },
  { id: 'features', label: 'Features' },
];

const FACTS = [
  { value: '3', label: 'documents matched', sub: 'order · delivery · invoice' },
  { value: '10', label: 'processing stages', sub: 'from L0 to L9' },
  { value: '2', label: 'stages only', sub: 'use the AI model' },
  { value: '100%', label: 'of the checks can be replayed', sub: 'without calling the model again' },
];

const PAINS = [
  {
    icon: Clock,
    title: 'Checked by hand, line by line',
    text: 'Every order, delivery and invoice is read and compared by hand: slow, repetitive work.',
  },
  {
    icon: Shuffle,
    title: 'Every supplier has its own format',
    text: 'Layouts and labels change from one supplier to another: "supp", "supplier", "vendor"…',
  },
  {
    icon: ScanLine,
    title: 'Poor scans',
    text: 'Crooked, noisy or pale pages: even reading them becomes uncertain.',
  },
  {
    icon: ShieldAlert,
    title: 'Money at risk',
    text: 'Paying for goods never delivered, or for a higher price or quantity, without seeing it.',
  },
];

const PILLARS = [
  {
    n: '01',
    icon: Eye,
    title: 'Read',
    text: 'A vision model turns each page into structured data, whatever the format of the supplier. Scans are straightened and cleaned first.',
  },
  {
    n: '02',
    icon: Calculator,
    title: 'Check',
    text: 'A solver checks quantity × price, discounts, VAT and totals of each document. The tolerances come from the printed decimals, they are never fixed in advance.',
  },
  {
    n: '03',
    icon: GitCompareArrows,
    title: 'Match',
    text: 'Each delivered or invoiced line is compared with the purchase order, strongest proof first: same reference, then a shared code, then similar text.',
  },
];

const PIPELINE = [
  { layers: 'L0 – L2', icon: FileStack, title: 'Reading the PDF', text: 'Pages split and rendered at 300 dpi; scans detected, straightened and cleaned.', ai: false },
  { layers: 'L3 – L4', icon: Brain, title: 'Identifying the pages', text: 'Each page is recognised as an order, a delivery note or an invoice, then grouped into documents.', ai: true },
  { layers: 'L5', icon: Wand2, title: 'Extracting the data', text: 'Headers, lines and totals as JSON, with a strict schema. An uncertain value stays empty.', ai: true },
  { layers: 'L6 – L7', icon: Calculator, title: 'Checking the amounts', text: 'Exact decimal numbers, then a full arithmetic check and a confidence score.', ai: false },
  { layers: 'L8', icon: GitCompareArrows, title: 'Matching', text: 'Order against delivery note and invoice, product by product and field by field.', ai: false },
  { layers: 'L9', icon: FileCheck2, title: 'Report and history', text: 'A detailed PDF report, and the whole history in PostgreSQL.', ai: false },
];

const OUTCOMES = [
  { tone: 'ok', label: 'Match', text: 'Quantities, prices and amounts agree.' },
  { tone: 'err', label: 'Quantity mismatch', text: 'Delivered less or more than ordered, with the exact difference.' },
  { tone: 'err', label: 'Price mismatch', text: 'Unit price or discount different from the order.' },
  { tone: 'err', label: 'Missing', text: 'Ordered, but not delivered or not invoiced.' },
  { tone: 'err', label: 'Extra', text: 'Delivered or invoiced, but never ordered.' },
  { tone: 'warn', label: 'To settle', text: 'Several lines are possible: you decide, the application does not guess.' },
];

const FEATURES = [
  { icon: Layers, title: 'Any supplier format', text: 'A field is recognised by its role in the document, not by its label.' },
  { icon: ScanLine, title: 'Scanned documents', text: 'Straightening, noise removal and better contrast with OpenCV.' },
  { icon: Ruler, title: 'Tolerances from the document', text: 'They follow the printed decimals: three for the Tunisian dinar.' },
  { icon: Fingerprint, title: 'Matching with evidence', text: 'A rare code is a strong proof; a tie is never settled at random.' },
  { icon: UserCheck, title: 'Human review', text: 'Correct a value, choose a candidate, move or detach a line.' },
  { icon: FileText, title: 'Report and history', text: 'A PDF report for each analysis, a dashboard and the whole history.' },
];

const PRINCIPLES = [
  { icon: RefreshCcw, title: 'Replayable', text: 'Only the reading calls the model. Everything else can be replayed for free, with the same result.' },
  { icon: Scale, title: 'The order is the reference', text: 'Delivery note and invoice are both matched with the order, so they cannot contradict each other.' },
  { icon: Hand, title: 'No guessing', text: 'An unreadable value stays empty; an ambiguity is reported, not settled.' },
  { icon: BadgeCheck, title: 'Revisions kept', text: 'Every human decision is replayed and saved with the analysis.' },
];

const STACK = ['Python', 'FastAPI', 'PostgreSQL', 'SQLAlchemy', 'Gemini Vision', 'OpenCV', 'PyMuPDF', 'WeasyPrint', 'React', 'Vite', 'Docker'];

export default function LandingPage() {
  const { status, user, logout } = useAuth();
  const navigate = useNavigate();
  const rootRef = useRef(null);
  const [scrolled, setScrolled] = useState(false);
  useReveal(rootRef);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const authed = status === 'authenticated';
  const enter = () => navigate(authed ? '/app' : '/login');
  const goto = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });

  return (
    <div className="landing" ref={rootRef}>
      {/* ------------------------------------------------------ navigation */}
      <header className={`lnav ${scrolled ? 'lnav-solid' : ''}`}>
        <div className="lnav-inner">
          <button className="lnav-brand" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>
            <Logo light={!scrolled} size={34} />
          </button>
          <nav className="lnav-links">
            {SECTIONS.map((s) => (
              <button key={s.id} onClick={() => goto(s.id)}>
                {s.label}
              </button>
            ))}
          </nav>
          <div className="lnav-actions">
            {authed ? (
              <button className="lnav-login" onClick={logout} title={user?.email}>
                Log out
              </button>
            ) : (
              <Link to="/login" className="lnav-login">
                Log in
              </Link>
            )}
            <button className="lbtn lbtn-primary lbtn-sm" onClick={enter}>
              {authed ? 'My workspace' : 'Open the application'}
              <ArrowRight size={15} />
            </button>
          </div>
        </div>
      </header>

      {/* ----------------------------------------------------------- hero */}
      <section className="hero">
        <div className="hero-grid-bg" />
        <div className="hero-inner">
          <div className="hero-copy">
            <span className="pill pill-dark reveal">
              <Sparkles size={14} /> Document AI · Purchase control
            </span>
            <h1 className="hero-title reveal">
              Concordance
              <span>Ordered, delivered, invoiced: finally in agreement.</span>
            </h1>
            <p className="hero-lead reveal">
              Concordance reads your purchase orders, delivery notes and invoices, checks
              their amounts and matches them line by line, then shows you exactly <b>what
              does not agree</b>.
            </p>
            <div className="hero-ctas reveal">
              <button className="lbtn lbtn-primary" onClick={enter}>
                {authed ? 'Open my workspace' : 'Start an analysis'}
                <ArrowRight size={17} />
              </button>
              <button className="lbtn lbtn-glass" onClick={() => goto('problem')}>
                See how it works
                <ArrowDown size={17} />
              </button>
            </div>
          </div>
          <div className="reveal reveal-delay">
            <HeroVisual />
          </div>
        </div>

        <div className="facts">
          {FACTS.map((f) => (
            <div key={f.label} className="fact reveal">
              <b>{f.value}</b>
              <span>{f.label}</span>
              <small>{f.sub}</small>
            </div>
          ))}
        </div>
      </section>

      {/* ---------------------------------------------------- problem */}
      <section id="problem" className="lsection">
        <div className="lsection-inner split">
          <div>
            <span className="section-kicker reveal">01 · Problem</span>
            <h2 className="section-title reveal">
              A necessary check, <em>still done by hand.</em>
            </h2>
            <p className="section-lead reveal">
              Before paying a supplier, a company checks that the invoice matches what was
              ordered and really delivered. This is often done by hand, document by
              document.
            </p>
            <blockquote className="question reveal">
              <span className="question-mark">?</span>
              How can orders, deliveries and invoices be matched automatically and reliably,
              when every document looks different and many are scanned, while a person still
              decides the unclear cases?
            </blockquote>
          </div>
          <div className="reveal reveal-delay">
            <ProblemVisual />
          </div>
        </div>

        <div className="lsection-inner">
          <div className="pain-grid">
            {PAINS.map((p) => (
              <article key={p.title} className="pain reveal">
                <span className="pain-icon">
                  <p.icon size={20} />
                </span>
                <h3>{p.title}</h3>
                <p>{p.text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* --------------------------------------------------------- solution */}
      <section id="solution" className="lsection lsection-tint">
        <div className="lsection-inner">
          <div className="section-head">
            <span className="section-kicker reveal">02 · Solution</span>
            <h2 className="section-title reveal">
              Three steps, <em>one PDF to upload.</em>
            </h2>
            <p className="section-lead reveal">
              You upload one PDF with the documents of a purchase. Concordance does the rest
              and shows you only what needs your attention.
            </p>
          </div>
          <div className="pillars">
            {PILLARS.map((p) => (
              <article key={p.n} className="pillar reveal">
                <div className="pillar-top">
                  <span className="pillar-icon">
                    <p.icon size={22} />
                  </span>
                  <span className="pillar-n">{p.n}</span>
                </div>
                <h3>{p.title}</h3>
                <p>{p.text}</p>
              </article>
            ))}
          </div>
          <div className="callout reveal">
            <UserCheck size={22} />
            <div>
              <strong>You have the last word.</strong>
              <span>
                When the application is not sure, it says so. You choose, correct or move a
                line, and everything is calculated again with your decisions.
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* ---------------------------------------------------- how it works */}
      <section id="how-it-works" className="lsection lsection-dark">
        <div className="lsection-inner">
          <div className="section-head">
            <span className="section-kicker section-kicker-light reveal">03 · How it works</span>
            <h2 className="section-title reveal">
              Ten stages, <em>with AI only where it helps.</em>
            </h2>
            <p className="section-lead reveal">
              Only the identification and the extraction call the model. Everything after
              them is plain calculation: same documents and same decisions, same result.
            </p>
          </div>
          <ol className="pipeline">
            {PIPELINE.map((s, i) => (
              <li key={s.title} className="pipe-step reveal" style={{ transitionDelay: `${i * 70}ms` }}>
                <div className="pipe-top">
                  <span className={`pipe-icon ${s.ai ? 'pipe-icon-ai' : ''}`}>
                    <s.icon size={20} />
                  </span>
                  <span className="pipe-layers">{s.layers}</span>
                </div>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
                <span className={`pipe-tag ${s.ai ? 'pipe-tag-ai' : ''}`}>
                  {s.ai ? (
                    <>
                      <Cpu size={12} /> Vision model </>
                  ) : (
                    <>
                      <Database size={12} /> Calculation
                    </>
                  )}
                </span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* --------------------------------------------------------- results */}
      <section id="results" className="lsection">
        <div className="lsection-inner">
          <div className="section-head">
            <span className="section-kicker reveal">04 · Results</span>
            <h2 className="section-title reveal">
              A clear answer <em>for every product.</em>
            </h2>
            <p className="section-lead reveal">
              Every line of the purchase order gets a status, with the exact gap and the
              reason of the match.
            </p>
          </div>
          <div className="outcomes">
            {OUTCOMES.map((o) => (
              <div key={o.label} className={`outcome outcome-${o.tone} reveal`}>
                <span className={`badge badge-${o.tone}`}>
                  <span className="badge-dot" />
                  {o.label}
                </span>
                <p>{o.text}</p>
              </div>
            ))}
          </div>

          <div className="preview-wrap reveal">
            <AppPreview />
            <div className="preview-caption">
              <ListChecks size={16} /> The results screen (invented data)
            </div>
          </div>
        </div>
      </section>

      {/* ---------------------------------------------------- features */}
      <section id="features" className="lsection lsection-tint">
        <div className="lsection-inner">
          <div className="section-head">
            <span className="section-kicker reveal">05 · Features</span>
            <h2 className="section-title reveal">
              Made for <em>real supplier documents.</em>
            </h2>
          </div>
          <div className="features">
            {FEATURES.map((f) => (
              <article key={f.title} className="feature reveal">
                <span className="feature-icon">
                  <f.icon size={20} />
                </span>
                <h3>{f.title}</h3>
                <p>{f.text}</p>
              </article>
            ))}
          </div>

          <div className="principles">
            {PRINCIPLES.map((p) => (
              <div key={p.title} className="principle reveal">
                <p.icon size={18} />
                <div>
                  <strong>{p.title}</strong>
                  <span>{p.text}</span>
                </div>
              </div>
            ))}
          </div>

          <div className="stack-row reveal">
            <span className="stack-label">Technologies</span>
            {STACK.map((t) => (
              <span key={t} className="stack-chip">
                {t}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* -------------------------------------------------------------- CTA */}
      <section className="lsection">
        <div className="lsection-inner">
          <div className="cta reveal">
            <div className="cta-glow" />
            <div>
              <h2>Ready to check your first purchase?</h2>
              <p>Upload a PDF: the result is ready in a few minutes.</p>
            </div>
            <button className="lbtn lbtn-accent" onClick={enter}>
              {authed ? 'Open my workspace' : 'Log in'}
              <ArrowRight size={17} />
            </button>
          </div>
        </div>
      </section>

      <footer className="lfoot">
        <div className="lfoot-inner">
          <Logo size={30} />
          <span>Automatic matching of purchase orders, delivery notes and invoices.</span>
          <span className="lfoot-right">v1.1</span>
        </div>
      </footer>
    </div>
  );
}
