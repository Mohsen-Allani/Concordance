import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Lock, Mail, User } from 'lucide-react';

import { useAuth } from '../context/AuthContext.jsx';
import Button from '../components/ui/Button.jsx';
import Logo from '../components/brand/Logo.jsx';
import { ReportCard } from './landing/Illustrations.jsx';

const MIN_PASSWORD_LENGTH = 8; // même règle que le backend (accounts.py)

/* Création de compte. Réutilise la mise en page et les styles de LoginPage. */
export default function RegisterPage() {
  const { register, status } = useAuth();
  const navigate = useNavigate();
  const [nom, setNom] = useState('');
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
      setError(`Mot de passe trop court (${MIN_PASSWORD_LENGTH} caractères minimum).`);
      return;
    }
    if (password !== confirm) {
      setError('Les deux mots de passe ne correspondent pas.');
      return;
    }
    setBusy(true);
    try {
      await register(nom.trim(), email.trim(), password);
      navigate('/app', { replace: true });
    } catch (err) {
      setError(err.message || 'Création du compte refusée');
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
          <span className="pill pill-dark">Nouveau compte</span>
          <h1>
            Ce qui est commandé, livré et facturé, <em>enfin d'accord.</em>
          </h1>
          <p>Créez votre compte pour déposer vos documents et suivre vos contrôles.</p>
        </div>
        <div className="login-visual">
          <ReportCard compact />
        </div>
      </section>

      <section className="login-main">
        <Link to="/connexion" className="login-back">
          <ArrowLeft size={15} /> Retour à la connexion
        </Link>

        <form className="login-form" onSubmit={submit}>
          <div className="login-form-head">
            <h2>Créer un compte</h2>
            <p>Vos analyses ne seront visibles que par vous.</p>
          </div>

          <label className="field">
            <span className="field-label">Nom complet</span>
            <span className="input-icon">
              <User size={16} />
              <input
                type="text"
                autoComplete="name"
                required
                value={nom}
                onChange={(e) => setNom(e.target.value)}
                placeholder="Prénom Nom"
              />
            </span>
          </label>
          <label className="field">
            <span className="field-label">Adresse e-mail</span>
            <span className="input-icon">
              <Mail size={16} />
              <input
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="prenom.nom@entreprise.com"
              />
            </span>
          </label>
          <label className="field">
            <span className="field-label">Mot de passe</span>
            <span className="input-icon">
              <Lock size={16} />
              <input
                type="password"
                autoComplete="new-password"
                required
                minLength={MIN_PASSWORD_LENGTH}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={`${MIN_PASSWORD_LENGTH} caractères minimum`}
              />
            </span>
          </label>
          <label className="field">
            <span className="field-label">Confirmer le mot de passe</span>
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
            Créer mon compte
          </Button>
          <p className="login-help">
            Déjà un compte ? <Link to="/connexion">Se connecter</Link>
          </p>
        </form>
      </section>
    </div>
  );
}
