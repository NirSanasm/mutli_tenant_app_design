// frontend/src/components/Navbar.jsx
import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { 
  Shield, 
  Layers, 
  CheckSquare, 
  Users, 
  LogOut, 
  Copy, 
  Check, 
  Building2,
  UserCheck
} from 'lucide-react';

export function Navbar({ activeTab, setActiveTab }) {
  const { user, tenantId, logout } = useAuth();
  const toast = useToast();
  const [copied, setCopied] = useState(false);

  const copyTenantId = () => {
    if (tenantId) {
      navigator.clipboard.writeText(tenantId);
      setCopied(true);
      toast.info('Tenant ID copied to clipboard');
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <header
      style={{
        position: 'sticky',
        top: 0,
        zIndex: 50,
        background: 'rgba(11, 15, 25, 0.85)',
        backdropFilter: 'blur(16px)',
        WebkitBackdropFilter: 'blur(16px)',
        borderBottom: '1px solid var(--border-subtle)',
        padding: '0.75rem 1.5rem',
      }}
    >
      <div
        style={{
          maxWidth: '1400px',
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          flexWrap: 'wrap',
        }}
      >
        {/* Brand & Tenant Info */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '10px',
                background: 'linear-gradient(135deg, #6366f1, #06b6d4)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                boxShadow: '0 4px 12px rgba(99, 102, 241, 0.3)',
              }}
            >
              <Shield size={20} color="#fff" />
            </div>
            <div>
              <span style={{ fontWeight: 800, fontSize: '1.1rem', letterSpacing: '-0.02em', color: '#fff' }}>
                Nexus<span style={{ color: '#06b6d4' }}>Tenant</span>
              </span>
            </div>
          </div>

          {/* Active Tenant Box */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              background: 'var(--bg-input)',
              padding: '0.35rem 0.75rem',
              borderRadius: 'var(--radius-full)',
              border: '1px solid var(--border-subtle)',
              fontSize: '0.8rem',
            }}
          >
            <Building2 size={14} color="#06b6d4" />
            <span style={{ color: 'var(--text-secondary)' }}>Tenant:</span>
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                color: '#38bdf8',
                maxWidth: '120px',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={tenantId}
            >
              {tenantId ? `${tenantId.substring(0, 8)}...` : 'Unknown'}
            </span>
            <button
              onClick={copyTenantId}
              style={{
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                color: copied ? '#10b981' : 'var(--text-muted)',
                padding: '2px',
                display: 'flex',
                alignItems: 'center',
              }}
              title="Copy full Tenant UUID"
            >
              {copied ? <Check size={13} /> : <Copy size={13} />}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <button
            onClick={() => setActiveTab('kanban')}
            className="btn btn-ghost btn-sm"
            style={{
              background: activeTab === 'kanban' ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
              color: activeTab === 'kanban' ? '#818cf8' : 'var(--text-secondary)',
              border: activeTab === 'kanban' ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
            }}
          >
            <Layers size={16} /> Projects & Kanban
          </button>
          <button
            onClick={() => setActiveTab('tasks')}
            className="btn btn-ghost btn-sm"
            style={{
              background: activeTab === 'tasks' ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
              color: activeTab === 'tasks' ? '#818cf8' : 'var(--text-secondary)',
              border: activeTab === 'tasks' ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
            }}
          >
            <CheckSquare size={16} /> All Tasks
          </button>
          <button
            onClick={() => setActiveTab('team')}
            className="btn btn-ghost btn-sm"
            style={{
              background: activeTab === 'team' ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
              color: activeTab === 'team' ? '#818cf8' : 'var(--text-secondary)',
              border: activeTab === 'team' ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
            }}
          >
            <Users size={16} /> Team & Invites
          </button>
        </nav>

        {/* User Identity & Logout */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-full)',
                background: 'linear-gradient(135deg, #4f46e5, #9333ea)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 700,
                fontSize: '0.85rem',
                color: '#fff',
              }}
            >
              {user?.email ? user.email.charAt(0).toUpperCase() : 'U'}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                {user?.email || 'User'}
              </span>
              <span style={{ fontSize: '0.7rem', color: user?.tenant_role === 'admin' ? '#f472b6' : 'var(--text-muted)' }}>
                {user?.tenant_role === 'admin' ? '🛡️ Tenant Admin' : '👤 Tenant Member'}
              </span>
            </div>
          </div>

          <button
            onClick={logout}
            className="btn btn-secondary btn-sm"
            title="Sign out"
            style={{ padding: '0.4rem 0.65rem' }}
          >
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </header>
  );
}
