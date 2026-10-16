// frontend/src/components/AuthView.jsx
import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api } from '../services/api';
import {
  slugifySubdomain,
  getSubdomainFromUrl,
  buildTenantUrl,
} from '../utils/subdomain';
import {
  Shield,
  Building2,
  Globe,
  Mail,
  Lock,
  UserPlus,
  LogIn,
  CheckCircle2,
  Key,
  Sparkles,
  ExternalLink,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';

export function AuthView() {
  const { login, register, subdomain, tenantInfo, changeSubdomain } = useAuth();
  const toast = useToast();

  const urlSubdomain = getSubdomainFromUrl();
  const [mode, setMode] = useState('login'); // 'login' | 'register' | 'accept-invite'

  // Form states
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [workspaceSlug, setWorkspaceSlug] = useState(urlSubdomain || subdomain || '');
  const [orgName, setOrgName] = useState('');
  const [inviteToken, setInviteToken] = useState('');
  const [loading, setLoading] = useState(false);

  // Subdomain availability check state for registration
  const [slugAvailability, setSlugAvailability] = useState(null); // null | { available: bool, checking: bool }
  const [autoSlug, setAutoSlug] = useState(true);

  // Sync workspace slug if subdomain changes
  useEffect(() => {
    if (urlSubdomain) {
      setWorkspaceSlug(urlSubdomain);
    } else if (subdomain) {
      setWorkspaceSlug(subdomain);
    }
  }, [urlSubdomain, subdomain]);

  // Handle Org Name changes in Registration (auto-generate clean subdomain)
  const handleOrgNameChange = (val) => {
    setOrgName(val);
    if (autoSlug) {
      const generated = slugifySubdomain(val);
      setWorkspaceSlug(generated);
      checkAvailability(generated);
    }
  };

  // Real-time subdomain availability checker
  const checkAvailability = async (slug) => {
    if (!slug || slug.length < 2) {
      setSlugAvailability(null);
      return;
    }
    setSlugAvailability((prev) => ({ ...prev, checking: true }));
    try {
      const res = await api.tenants.checkAvailability(slug);
      setSlugAvailability({ available: res.available, checking: false });
    } catch {
      setSlugAvailability(null);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      if (mode === 'login') {
        const targetSlug = urlSubdomain || workspaceSlug.trim().toLowerCase();
        if (!targetSlug) {
          toast.error('Please specify your organization workspace subdomain');
          setLoading(false);
          return;
        }
        if (!email || !password) {
          toast.error('Please enter your email and password');
          setLoading(false);
          return;
        }

        await login(email, password, targetSlug);
        toast.success(`Welcome back! Signed in to ${targetSlug}.`);
      } else if (mode === 'register') {
        const cleanSlug = workspaceSlug.trim().toLowerCase();
        if (!orgName.trim()) {
          toast.error('Please enter your organization name');
          setLoading(false);
          return;
        }
        if (!cleanSlug) {
          toast.error('Please enter a workspace subdomain for your organization');
          setLoading(false);
          return;
        }
        if (!email || !password) {
          toast.error('Please enter an admin email and password');
          setLoading(false);
          return;
        }

        await register({
          email,
          password,
          organizationName: orgName.trim(),
          subdomain: cleanSlug,
        });

        toast.success(`Organization ${orgName} registered successfully!`);
      } else if (mode === 'accept-invite') {
        if (!inviteToken || !password) {
          toast.error('Please enter the invite token and new password');
          setLoading(false);
          return;
        }
        await api.invitations.accept(inviteToken, password);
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
          maxWidth: '480px',
          padding: '2.5rem 2.25rem',
          position: 'relative',
        }}
      >
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
          <div
            style={{
              width: '56px',
              height: '56px',
              borderRadius: '16px',
              background: 'linear-gradient(135deg, #6366f1, #06b6d4)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
              boxShadow: '0 8px 24px rgba(99, 102, 241, 0.45)',
            }}
          >
            <Shield size={28} color="#ffffff" />
          </div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800, letterSpacing: '-0.025em', color: '#fff' }}>
            Nexus Workspace
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.35rem' }}>
            Multi-Tenant Enterprise Task Platform
          </p>
        </div>

        {/* Dynamic Subdomain Banner if accessed via subdomain */}
        {urlSubdomain && (
          <div
            style={{
              background: 'rgba(99, 102, 241, 0.08)',
              border: '1px solid rgba(99, 102, 241, 0.25)',
              borderRadius: 'var(--radius-md)',
              padding: '0.85rem 1rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '1.5rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <div
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: '8px',
                  background: 'rgba(99, 102, 241, 0.2)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#818cf8',
                }}
              >
                <Building2 size={18} />
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.925rem', color: '#fff' }}>
                  {tenantInfo?.name || urlSubdomain}
                </div>
                <div style={{ fontSize: '0.75rem', color: '#a5b4fc', fontFamily: 'var(--font-mono)' }}>
                  {urlSubdomain}.localhost
                </div>
              </div>
            </div>
            <span
              style={{
                fontSize: '0.7rem',
                background: 'rgba(16, 185, 129, 0.15)',
                color: '#34d399',
                border: '1px solid rgba(16, 185, 129, 0.3)',
                padding: '2px 8px',
                borderRadius: '12px',
                fontWeight: 600,
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
              }}
            >
              <CheckCircle2 size={11} /> Workspace Verified
            </span>
          </div>
        )}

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
            <Key size={14} /> Invite Token
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit}>
          {/* Mode: REGISTER - Organization details */}
          {mode === 'register' && (
            <>
              <div className="form-group">
                <label className="form-label">
                  <span>Organization Name</span>
                </label>
                <div style={{ position: 'relative' }}>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Acme Corporation"
                    value={orgName}
                    onChange={(e) => handleOrgNameChange(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="form-group">
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginBottom: '0.35rem',
                  }}
                >
                  <label className="form-label" style={{ marginBottom: 0 }}>
                    <span>Workspace Subdomain</span>
                  </label>
                  {slugAvailability && (
                    <span
                      style={{
                        fontSize: '0.725rem',
                        fontWeight: 600,
                        color: slugAvailability.available ? '#34d399' : '#f87171',
                      }}
                    >
                      {slugAvailability.checking
                        ? 'Checking...'
                        : slugAvailability.available
                        ? '✓ Subdomain Available'
                        : '✗ Already Taken'}
                    </span>
                  )}
                </div>
                <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. acme"
                    value={workspaceSlug}
                    onChange={(e) => {
                      setAutoSlug(false);
                      const clean = slugifySubdomain(e.target.value);
                      setWorkspaceSlug(clean);
                      checkAvailability(clean);
                    }}
                    required
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.85rem',
                      paddingRight: '110px',
                    }}
                  />
                  <span
                    style={{
                      position: 'absolute',
                      right: '12px',
                      color: 'var(--text-muted)',
                      fontSize: '0.8rem',
                      fontFamily: 'var(--font-mono)',
                      pointerEvents: 'none',
                    }}
                  >
                    .localhost:5173
                  </span>
                </div>
                <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                  Your team will access their workspace at{' '}
                  <strong style={{ color: '#818cf8' }}>
                    {workspaceSlug || 'workspace'}.localhost:5173
                  </strong>
                </span>
              </div>
            </>
          )}

          {/* Mode: LOGIN - Workspace selector (only shown when NOT on a subdomain) */}
          {mode === 'login' && !urlSubdomain && (
            <div className="form-group">
              <label className="form-label">
                <span>Organization Workspace</span>
              </label>
              <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. acme"
                  value={workspaceSlug}
                  onChange={(e) => {
                    const clean = slugifySubdomain(e.target.value);
                    setWorkspaceSlug(clean);
                    changeSubdomain(clean);
                  }}
                  required
                  style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.85rem',
                    paddingRight: '110px',
                  }}
                />
                <span
                  style={{
                    position: 'absolute',
                    right: '12px',
                    color: 'var(--text-muted)',
                    fontSize: '0.8rem',
                    fontFamily: 'var(--font-mono)',
                    pointerEvents: 'none',
                  }}
                >
                  .localhost
                </span>
              </div>
              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                Enter your team's workspace slug (e.g. <code>acme</code>).
              </span>
            </div>
          )}

          {/* Invite Token Input */}
          {mode === 'accept-invite' && (
            <div className="form-group">
              <label className="form-label">
                <span>Invitation Token</span>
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
                Tokens are sent via email or provided by your organization administrator.
              </span>
            </div>
          )}

          {/* Email input for Login and Register */}
          {mode !== 'accept-invite' && (
            <div className="form-group">
              <label className="form-label">
                <span>{mode === 'register' ? 'Admin Email Address' : 'Email Address'}</span>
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

          {/* Password */}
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
                <LogIn size={16} />{' '}
                {tenantInfo?.name ? `Sign In to ${tenantInfo.name}` : 'Sign In to Workspace'}
              </>
            ) : mode === 'register' ? (
              <>
                <UserPlus size={16} /> Create Workspace & Account
              </>
            ) : (
              <>
                <CheckCircle2 size={16} /> Activate Account
              </>
            )}
          </button>
        </form>

        {/* Helper for local dev: jump to subdomain URL */}
        {mode === 'login' && !urlSubdomain && workspaceSlug && (
          <div
            style={{
              marginTop: '1.25rem',
              textAlign: 'center',
              fontSize: '0.8rem',
              color: 'var(--text-secondary)',
            }}
          >
            <a
              href={buildTenantUrl(workspaceSlug)}
              style={{
                color: '#818cf8',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                textDecoration: 'none',
              }}
            >
              Open dedicated workspace domain <ExternalLink size={12} />
            </a>
          </div>
        )}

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
          <span>PostgreSQL Row-Level Security & Subdomain Tenant Isolation</span>
        </div>
      </div>
    </div>
  );
}
