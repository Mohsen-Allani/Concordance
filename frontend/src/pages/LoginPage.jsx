import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  FileSearch,
  GitCompareArrows,
  Lock,
  LogOut,
  Mail,
  ShieldCheck,
} from 'lucide-react';

import { useAuth } from '../context/AuthContext.jsx';
import Button from '../components/ui/Button.jsx';
import Logo from '../components/brand/Logo.jsx';
import { ReportCard } from './landing/Illustrations.jsx';

const POINTS = [
  { icon: FileSearch, title: 'Automatic reading', text: 'Orders, delivery notes and invoices, native or scanned.' },
  { icon: ShieldCheck, title: 'Arithmetic check', text: 'Quantities, prices, discounts, VAT and totals.' },
  { icon: GitCompareArrows, title: 'Three-way matching', text: 'Every line compared with the order.' },
];

export default function LoginPage() {
  const { login, logout, status, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      await login(email.trim(), password);
      navigate(location.state?.from?.pathname || '/app', { replace: true });
    } catch (err) {
      setError(err.message || 'Login refused');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <section className="login-aside">
        <Link to="/" className="login-logo">
          <Logo light size={36} />
        </Link>

        <div className="login-pitch">
          <span className="pill pill-dark">Workspace</span>
          <h1>
            What was ordered, delivered and invoiced, <em>finally in agreement.</em>
          </h1>
          <p>Log in to upload your documents and follow your checks.</p>
        </div>

        <div className="login-visual">
          <ReportCard compact />
        </div>

        <ul className="login-points">
          {POINTS.map((p) => (
            <li key={p.title}>
              <span className="login-point-icon">
                <p.icon size={17} />
              </span>
              <div>
                <strong>{p.title}</strong>
                <span>{p.text}</span>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="login-main">
        <Link to="/" className="login-back">
          <ArrowLeft size={15} /> Back to the home page
        </Link>

        {status === 'authenticated' ? (
          <div className="login-form">
            <div className="login-form-head">
              <h2>You are already logged in</h2>
              <p>
                Logged in as <b>{user?.name}</b>
                {user?.email ? ` (${user.email})` : ''}.
              </p>
            </div>
            <Button variant="primary" size="lg" className="btn-block" icon={ArrowRight} onClick={() => navigate('/app')}>
              Open my workspace
            </Button>
            <Button size="lg" className="btn-block" icon={LogOut} onClick={logout}>
              Use another account
            </Button>
          </div>
        ) : (
          <form className="login-form" onSubmit={submit}>
            <div className="login-form-head">
              <h2>Welcome back</h2>
              <p>Log in with your account.</p>
            </div>

            <label className="field">
              <span className="field-label">E-mail address</span>
              <span className="input-icon">
                <Mail size={16} />
                <input
                  type="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                />
              </span>
            </label>
            <label className="field">
              <span className="field-label">Password</span>
              <span className="input-icon">
                <Lock size={16} />
                <input
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                />
              </span>
            </label>

            {error && (
              <div className="form-error">
                <AlertCircle size={16} /> {error}
              </div>
            )}

            <Button type="submit" variant="primary" size="lg" loading={busy} className="btn-block">
              Log in
            </Button>
            <p className="login-help">
              No account yet? <Link to="/register">Create an account</Link>
            </p>
          </form>
        )}
      </section>
    </div>
  );
}
