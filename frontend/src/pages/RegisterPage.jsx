import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Lock, Mail, User } from 'lucide-react';

import { useAuth } from '../context/AuthContext.jsx';
import Button from '../components/ui/Button.jsx';
import Logo from '../components/brand/Logo.jsx';
import { ReportCard } from './landing/Illustrations.jsx';

const MIN_PASSWORD_LENGTH = 8; // same rule as the backend (accounts.py)

/* Create an account. Same layout and styles as LoginPage. */
export default function RegisterPage() {
  const { register, status } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (status === 'authenticated') return <Navigate to="/app" replace />;

  async function submit(e) {
    e.preventDefault();
    setError('');
    if (password.length < MIN_PASSWORD_LENGTH) {
      setError(`Password too short (${MIN_PASSWORD_LENGTH} characters minimum).`);
      return;
    }
    if (password !== confirm) {
      setError('The two passwords are different.');
      return;
    }
    setBusy(true);
    try {
      await register(name.trim(), email.trim(), password);
      navigate('/app', { replace: true });
    } catch (err) {
      setError(err.message || 'The account was refused');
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
          <span className="pill pill-dark">New account</span>
          <h1>
            What was ordered, delivered and invoiced, <em>finally in agreement.</em>
          </h1>
          <p>Create your account to upload your documents and follow your checks.</p>
        </div>
        <div className="login-visual">
          <ReportCard compact />
        </div>
      </section>

      <section className="login-main">
        <Link to="/login" className="login-back">
          <ArrowLeft size={15} /> Back to the login page
        </Link>

        <form className="login-form" onSubmit={submit}>
          <div className="login-form-head">
            <h2>Create an account</h2>
            <p>Only you will see your analyses.</p>
          </div>

          <label className="field">
            <span className="field-label">Full name</span>
            <span className="input-icon">
              <User size={16} />
              <input
                type="text"
                autoComplete="name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="First and last name"
              />
            </span>
          </label>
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
                autoComplete="new-password"
                required
                minLength={MIN_PASSWORD_LENGTH}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={`${MIN_PASSWORD_LENGTH} characters minimum`}
              />
            </span>
          </label>
          <label className="field">
            <span className="field-label">Confirm the password</span>
            <span className="input-icon">
              <Lock size={16} />
              <input
                type="password"
                autoComplete="new-password"
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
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
            Create my account
          </Button>
          <p className="login-help">
            Already have an account? <Link to="/login">Log in</Link>
          </p>
        </form>
      </section>
    </div>
  );
}
