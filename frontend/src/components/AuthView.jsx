// frontend/src/components/AuthView.jsx
import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api } from '../services/api';
import { Shield, Sparkles, Key, Mail, Lock, UserPlus, LogIn, CheckCircle2, Copy } from 'lucide-react';

function generateUUID() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export function AuthView() {
  const { login, register } = useAuth();
  const toast = useToast();

  const [mode, setMode] = useState('login'); // 'login' | 'register' | 'accept-invite'
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantId, setTenantId] = useState('');
  const [inviteToken, setInviteToken] = useState('');
  const [loading, setLoading] = useState(false);

  const handleQuickNewTenant = () => {
    const newId = generateUUID();
    setTenantId(newId);
    toast.info('Generated new Tenant UUID!');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      if (mode === 'login') {
        if (!email || !password || !tenantId) {
          toast.error('Please fill in email, password, and tenant ID');
          setLoading(false);
          return;
        }
        await login(email, password, tenantId);
        toast.success('Welcome back! Successfully authenticated.');
      } else if (mode === 'register') {
        if (!email || !password || !tenantId) {
          toast.error('Please fill in email, password, and tenant ID');
          setLoading(false);
          return;
        }
        await register(email, password, tenantId);
        toast.success('Tenant account created successfully!');
      } else if (mode === 'accept-invite') {
        if (!inviteToken || !password) {
          toast.error('Please enter the invite token and new password');
          setLoading(false);
          return;
        }
        const res = await api.invitations.accept(inviteToken, password);
        toast.success('Account created from invitation! You can now sign in.');
        setMode('login');
      }
    } catch (err) {
      toast.error(err.message || 'Operation failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '2rem 1rem',
      }}
    >
      <div
        className="glass-panel"
        style={{
          width: '100%',
          maxWidth: '460px',
          padding: '2.5rem 2rem',
          position: 'relative',
        }}
      >
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <div
            style={{
              width: '54px',
              height: '54px',
              borderRadius: '16px',
              background: 'linear-gradient(135deg, #6366f1, #06b6d4)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
              boxShadow: '0 8px 20px rgba(99, 102, 241, 0.4)',
            }}
          >
            <Shield size={28} color="#ffffff" />
          </div>
          <h1 style={{ fontSize: '1.65rem', fontWeight: 800, letterSpacing: '-0.02em', color: '#fff' }}>
            Nexus Workspace
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.35rem' }}>
            Multi-Tenant Enterprise Task Architecture
          </p>
        </div>

        {/* Tab switch */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr 1fr',
            background: 'var(--bg-input)',
            padding: '4px',
            borderRadius: 'var(--radius-md)',
            marginBottom: '1.75rem',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setMode('login')}
            style={{
              background: mode === 'login' ? 'var(--primary)' : 'transparent',
              color: mode === 'login' ? '#fff' : 'var(--text-secondary)',
              fontWeight: 600,
            }}
          >
            <LogIn size={14} /> Sign In
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setMode('register')}
            style={{
              background: mode === 'register' ? 'var(--primary)' : 'transparent',
              color: mode === 'register' ? '#fff' : 'var(--text-secondary)',
              fontWeight: 600,
            }}
          >
            <UserPlus size={14} /> Register
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setMode('accept-invite')}
            style={{
              background: mode === 'accept-invite' ? 'var(--primary)' : 'transparent',
              color: mode === 'accept-invite' ? '#fff' : 'var(--text-secondary)',
              fontWeight: 600,
            }}
          >
            <Key size={14} /> Accept Invite
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit}>
          {mode !== 'accept-invite' && (
            <div className="form-group">
              <label className="form-label">
                <span>Tenant UUID</span>
                {mode === 'register' && (
                  <button
                    type="button"
                    onClick={handleQuickNewTenant}
                    className="btn btn-ghost btn-sm"
                    style={{ padding: '0 4px', fontSize: '0.75rem', color: '#38bdf8' }}
                  >
                    <Sparkles size={12} /> Auto-Generate New
                  </button>
                )}
              </label>
              <div style={{ position: 'relative' }}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
                  value={tenantId}
                  onChange={(e) => setTenantId(e.target.value.trim())}
                  required
                  style={{ fontFamily: 'var(--font-mono)', fontSize: '0.825rem' }}
                />
              </div>
              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                {mode === 'register'
                  ? 'All users within this Tenant ID will share isolated workspaces.'
                  : 'Enter your organization’s Tenant UUID.'}
              </span>
            </div>
          )}

          {mode === 'accept-invite' && (
            <div className="form-group">
              <label className="form-label">
                <span>Invite Token</span>
              </label>
              <input
                type="text"
                className="form-input"
                placeholder="Paste invitation token"
                value={inviteToken}
                onChange={(e) => setInviteToken(e.target.value.trim())}
                required
                style={{ fontFamily: 'var(--font-mono)' }}
              />
              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                Tokens are sent via email or generated by your tenant admin.
              </span>
            </div>
          )}

          {mode !== 'accept-invite' && (
            <div className="form-group">
              <label className="form-label">
                <span>Email Address</span>
              </label>
              <input
                type="email"
                className="form-input"
                placeholder="you@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value.trim())}
                required
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label">
              <span>{mode === 'accept-invite' ? 'Choose New Password' : 'Password'}</span>
            </label>
            <input
              type="password"
              className="form-input"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%', marginTop: '0.75rem', padding: '0.75rem' }}
            disabled={loading}
          >
            {loading ? (
              'Processing...'
            ) : mode === 'login' ? (
              <>
                <LogIn size={16} /> Sign In to Tenant
              </>
            ) : mode === 'register' ? (
              <>
                <UserPlus size={16} /> Create Account
              </>
            ) : (
              <>
                <CheckCircle2 size={16} /> Activate Account
              </>
            )}
          </button>
        </form>

        {/* Security badge footer */}
        <div
          style={{
            marginTop: '2rem',
            paddingTop: '1.25rem',
            borderTop: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '0.5rem',
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
          }}
        >
          <Shield size={14} color="#10b981" />
          <span>PostgreSQL Row-Level Security (RLS) Protected</span>
        </div>
      </div>
    </div>
  );
}
