// frontend/src/components/TeamView.jsx
import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { useAuth } from '../context/AuthContext';
import {
  Users,
  UserPlus,
  Mail,
  Shield,
  Key,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check
} from 'lucide-react';

export function TeamView() {
  const { user } = useAuth();
  const toast = useToast();

  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);

  // Invite form state
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('not_admin');
  const [inviting, setInviting] = useState(false);

  // Accept invite simulator modal
  const [showAcceptModal, setShowAcceptModal] = useState(false);
  const [acceptToken, setAcceptToken] = useState('');
  const [acceptPassword, setAcceptPassword] = useState('');
  const [accepting, setAccepting] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.users.list();
      setUsers(data || []);
    } catch (err) {
      toast.error('Failed to load team users: ' + err.message);
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleSendInvite = async (e) => {
    e.preventDefault();
    if (!inviteEmail.trim()) {
      toast.error('Email is required');
      return;
    }

    setInviting(true);
    try {
      await api.invitations.invite(inviteEmail.trim(), inviteRole);
      toast.success(`Invitation sent to ${inviteEmail}! Check terminal or sent_emails.log`);
      setInviteEmail('');
      setShowInviteModal(false);
    } catch (err) {
      toast.error(err.message || 'Failed to send invitation. Only admins can invite.');
    } finally {
      setInviting(false);
    }
  };

  const handleAcceptInvite = async (e) => {
    e.preventDefault();
    if (!acceptToken.trim() || !acceptPassword) {
      toast.error('Both token and password are required');
      return;
    }

    setAccepting(true);
    try {
      await api.invitations.accept(acceptToken.trim(), acceptPassword);
      toast.success('Account successfully registered from invitation!');
      setAcceptToken('');
      setAcceptPassword('');
      setShowAcceptModal(false);
      await loadUsers();
    } catch (err) {
      toast.error(err.message || 'Invalid or expired invitation token');
    } finally {
      setAccepting(false);
    }
  };

  return (
    <div style={{ maxWidth: '1400px', margin: '0 auto', padding: '1.5rem' }}>
      {/* Header Bar */}
      <div
        className="glass-panel"
        style={{
          padding: '1.5rem',
          marginBottom: '1.75rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          flexWrap: 'wrap',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '10px',
                background: 'rgba(99, 102, 241, 0.2)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Users size={20} color="#818cf8" />
            </div>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800, color: '#fff' }}>
              Tenant Members & Invitations
            </h2>
          </div>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginTop: '0.35rem' }}>
            Users registered under your Tenant partition with automatic Row-Level Security
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <button
            onClick={() => setShowAcceptModal(true)}
            className="btn btn-secondary btn-sm"
          >
            <Key size={15} /> Redeem Invite Token
          </button>
          <button
            onClick={() => setShowInviteModal(true)}
            className="btn btn-primary btn-sm"
          >
            <UserPlus size={15} /> Invite New Member
          </button>
        </div>
      </div>

      {/* Users table */}
      <div className="glass-panel" style={{ overflow: 'hidden', marginBottom: '2rem' }}>
        <div style={{ padding: '1rem 1.25rem', borderBottom: '1px solid var(--border-subtle)' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#fff' }}>
            Active Users ({users.length})
          </h3>
        </div>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
            Loading users...
          </div>
        ) : users.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
            No users found in this tenant.
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
              <thead>
                <tr style={{ background: 'rgba(0, 0, 0, 0.25)', borderBottom: '1px solid var(--border-subtle)' }}>
                  <th style={{ padding: '0.85rem 1.25rem', color: 'var(--text-secondary)', fontWeight: 600 }}>User Email</th>
                  <th style={{ padding: '0.85rem 1.25rem', color: 'var(--text-secondary)', fontWeight: 600 }}>User UUID</th>
                  <th style={{ padding: '0.85rem 1.25rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Tenant Role</th>
                  <th style={{ padding: '0.85rem 1.25rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => {
                  const isCurrent = u.id === user?.id;
                  return (
                    <tr
                      key={u.id}
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        background: isCurrent ? 'rgba(99, 102, 241, 0.05)' : 'transparent',
                      }}
                    >
                      <td style={{ padding: '1rem 1.25rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                          <div
                            style={{
                              width: '32px',
                              height: '32px',
                              borderRadius: 'var(--radius-full)',
                              background: 'linear-gradient(135deg, #4f46e5, #06b6d4)',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                              fontSize: '0.8rem',
                              fontWeight: 700,
                              color: '#fff',
                            }}
                          >
                            {u.email.charAt(0).toUpperCase()}
                          </div>
                          <div>
                            <span style={{ fontWeight: 600, color: '#fff' }}>{u.email}</span>
                            {isCurrent && (
                              <span style={{ marginLeft: '0.5rem', fontSize: '0.7rem', color: '#38bdf8' }}>
                                (You)
                              </span>
                            )}
                          </div>
                        </div>
                      </td>
                      <td style={{ padding: '1rem 1.25rem', color: 'var(--text-muted)' }}>
                        <span className="code-tag">{u.id}</span>
                      </td>
                      <td style={{ padding: '1rem 1.25rem' }}>
                        <span
                          className={`badge ${
                            u.tenant_role === 'admin' ? 'badge-admin' : 'badge-member'
                          }`}
                        >
                          {u.tenant_role === 'admin' ? '🛡️ Tenant Admin' : '👤 Member'}
                        </span>
                      </td>
                      <td style={{ padding: '1rem 1.25rem' }}>
                        <span className="badge badge-completed">
                          <CheckCircle2 size={12} /> Active
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* RLS Multi-Tenant Explainer Box */}
      <div
        className="glass-panel"
        style={{
          padding: '1.5rem',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
          gap: '1.5rem',
        }}
      >
        <div>
          <h4 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#fff', marginBottom: '0.4rem' }}>
            🔒 How Multi-Tenancy Works
          </h4>
          <p style={{ fontSize: '0.825rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
            Every API request sets session variables <code>app.current_tenant_id</code> and <code>app.current_user_id</code>. PostgreSQL Row-Level Security automatically prevents users from accessing or modifying tasks, projects, or invitations from any other tenant.
          </p>
        </div>

        <div>
          <h4 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#fff', marginBottom: '0.4rem' }}>
            ✉️ Invitation Workflow
          </h4>
          <p style={{ fontSize: '0.825rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
            When an admin sends an invite, a secure token is generated and logged to <code>sent_emails.log</code>. The invitee accepts using the token and sets their password, automatically attaching them to the tenant without leaking other tenants.
          </p>
        </div>
      </div>

      {/* Invite Modal */}
      {showInviteModal && (
        <div className="modal-overlay" onClick={() => setShowInviteModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '440px' }}>
            <div className="modal-header">
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#fff' }}>Invite New Member</h3>
              <button onClick={() => setShowInviteModal(false)} className="btn btn-ghost btn-sm btn-icon">
                ✕
              </button>
            </div>
            <form onSubmit={handleSendInvite}>
              <div className="modal-body">
                <div className="form-group">
                  <label className="form-label">Invitee Email Address</label>
                  <input
                    type="email"
                    className="form-input"
                    placeholder="colleague@company.com"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    autoFocus
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Tenant Role</label>
                  <select
                    className="form-select"
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value)}
                  >
                    <option value="not_admin">Standard Member (not_admin)</option>
                    <option value="admin">Tenant Administrator (admin)</option>
                  </select>
                  <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                    Only tenant admins can invite other members.
                  </span>
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm"
                  disabled={inviting}
                >
                  {inviting ? 'Sending...' : 'Send Invitation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Accept Invite Modal */}
      {showAcceptModal && (
        <div className="modal-overlay" onClick={() => setShowAcceptModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '460px' }}>
            <div className="modal-header">
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#fff' }}>Redeem Invitation Token</h3>
              <button onClick={() => setShowAcceptModal(false)} className="btn btn-ghost btn-sm btn-icon">
                ✕
              </button>
            </div>
            <form onSubmit={handleAcceptInvite}>
              <div className="modal-body">
                <div className="form-group">
                  <label className="form-label">Invitation Token</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Paste token from email or sent_emails.log"
                    value={acceptToken}
                    onChange={(e) => setAcceptToken(e.target.value)}
                    style={{ fontFamily: 'var(--font-mono)', fontSize: '0.825rem' }}
                    required
                  />
                  <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                    The raw 32-character token generated during invitation.
                  </span>
                </div>

                <div className="form-group">
                  <label className="form-label">Set New Account Password</label>
                  <input
                    type="password"
                    className="form-input"
                    placeholder="••••••••"
                    value={acceptPassword}
                    onChange={(e) => setAcceptPassword(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  onClick={() => setShowAcceptModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm"
                  disabled={accepting}
                >
                  {accepting ? 'Activating...' : 'Redeem & Create Account'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
