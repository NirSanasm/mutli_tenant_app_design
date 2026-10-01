// frontend/src/App.jsx
import React, { useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { AuthView } from './components/AuthView';
import { Navbar } from './components/Navbar';
import { ProjectsKanbanView } from './components/ProjectsKanbanView';
import { AllTasksView } from './components/AllTasksView';
import { TeamView } from './components/TeamView';
import { ShieldCheck, Database, Lock } from 'lucide-react';

function MainApp() {
  const { isAuthenticated, loading } = useAuth();
  const [activeTab, setActiveTab] = useState('kanban'); // 'kanban' | 'tasks' | 'team'

  if (loading) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '1rem',
          color: 'var(--text-secondary)',
        }}
      >
        <div
          style={{
            width: '42px',
            height: '42px',
            borderRadius: '50%',
            border: '3px solid rgba(99, 102, 241, 0.2)',
            borderTopColor: '#6366f1',
            animation: 'spin 0.8s linear infinite',
          }}
        />
        <style>
          {`@keyframes spin { to { transform: rotate(360deg); } }`}
        </style>
        <span style={{ fontSize: '0.9rem', fontWeight: 500 }}>Connecting to Multi-Tenant Platform...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <AuthView />;
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Navbar activeTab={activeTab} setActiveTab={setActiveTab} />

      <main style={{ flex: 1, paddingBottom: '3rem' }}>
        {activeTab === 'kanban' && <ProjectsKanbanView />}
        {activeTab === 'tasks' && <AllTasksView />}
        {activeTab === 'team' && <TeamView />}
      </main>

      {/* Global Status Footer */}
      <footer
        style={{
          borderTop: '1px solid var(--border-subtle)',
          padding: '1rem 1.5rem',
          background: 'rgba(11, 15, 25, 0.75)',
          fontSize: '0.775rem',
          color: 'var(--text-muted)',
        }}
      >
        <div
          style={{
            maxWidth: '1400px',
            margin: '0 auto',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: '#10b981' }}>
              <ShieldCheck size={14} /> PostgreSQL RLS Active
            </span>
            <span>•</span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <Database size={14} /> Tenant Session Isolation
            </span>
          </div>

          <div>
            <span>Nexus Multi-Tenant OS • FastAPI + React SPA</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <MainApp />
      </ToastProvider>
    </AuthProvider>
  );
}
