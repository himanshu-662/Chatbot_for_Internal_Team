import React, { useState } from 'react';
import { Shield, Eye, EyeOff, ArrowRight, Lock } from 'lucide-react';
import { loginUser, registerUser } from '../api';

const DEMO_ACCOUNTS = [
  { label: 'Admin', email: 'admin@dms.internal', pass: 'Admin@123', scope: 'All tiers + Console' },
  { label: 'Management', email: 'exec@dms.internal', pass: 'Exec@123', scope: 'All 5 doc tiers' },
  { label: 'Engineering', email: 'eng@dms.internal', pass: 'Eng@123', scope: 'Public + Engineering' },
  { label: 'HR', email: 'hr@dms.internal', pass: 'Hr@123', scope: 'Public + HR' },
  { label: 'Finance', email: 'fin@dms.internal', pass: 'Fin@123', scope: 'Public + Finance' },
  { label: 'Employee', email: 'employee@dms.internal', pass: 'Emp@123', scope: 'Public only' },
];

export default function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data =
        mode === 'login'
          ? await loginUser({ email, password })
          : await registerUser({ email, fullName, password });
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (acct) => {
    setError('');
    setEmail(acct.email);
    setPassword(acct.pass);
    setMode('login');
    setLoading(true);
    try {
      const data = await loginUser({ email: acct.email, password: acct.pass });
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message || 'Sign in failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <div className="brand-mark">
            <Shield size={16} />
          </div>
          <div>
            <div className="brand-name">DMS Internal Docs</div>
            <div className="auth-brand-sub">Role-based knowledge assistant</div>
          </div>
        </div>

        <h1 className="auth-title">
          {mode === 'login' ? 'Sign in to your workspace' : 'Create an employee account'}
        </h1>
        <p className="auth-sub">
          {mode === 'login'
            ? 'Your role determines which company folders you can search.'
            : 'New accounts start with Public access. Admins can upgrade your role anytime.'}
        </p>

        <form onSubmit={handleSubmit} className="auth-form">
          {mode === 'register' && (
            <label className="field">
              <span>Full name</span>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Jordan Taylor"
                autoComplete="name"
              />
            </label>
          )}

          <label className="field">
            <span>Work email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@dms.internal"
              autoComplete="email"
            />
          </label>

          <label className="field">
            <span>Password</span>
            <div className="pwd-wrap">
              <input
                type={showPwd ? 'text' : 'password'}
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'At least 6 characters' : 'Enter password'}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              />
              <button
                type="button"
                className="pwd-toggle"
                onClick={() => setShowPwd((v) => !v)}
                aria-label={showPwd ? 'Hide password' : 'Show password'}
              >
                {showPwd ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
          </label>

          {error && <div className="alert alert-error">{error}</div>}

          <button type="submit" className="btn btn-primary auth-submit" disabled={loading}>
            <span>{loading ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Create account'}</span>
            <ArrowRight size={14} />
          </button>
        </form>

        <div className="auth-switch">
          {mode === 'login' ? (
            <>
              New here?{' '}
              <button type="button" className="link-btn" onClick={() => { setMode('register'); setError(''); }}>
                Create an account
              </button>
            </>
          ) : (
            <>
              Already have an account?{' '}
              <button type="button" className="link-btn" onClick={() => { setMode('login'); setError(''); }}>
                Sign in
              </button>
            </>
          )}
        </div>

        <div className="demo-divider">
          <span>
            <Lock size={11} /> Quick demo accounts (SQLite seeded)
          </span>
        </div>

        <div className="demo-grid">
          {DEMO_ACCOUNTS.map((acct) => (
            <button
              key={acct.email}
              type="button"
              className="demo-btn"
              disabled={loading}
              onClick={() => quickLogin(acct)}
            >
              <strong>{acct.label}</strong>
              <span>{acct.scope}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
