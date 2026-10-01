// frontend/src/components/ProjectsKanbanView.jsx
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { useAuth } from '../context/AuthContext';
import { ManageMembersModal } from './ManageMembersModal';
import { CreateTaskModal } from './CreateTaskModal';
import {
  FolderPlus,
  Plus,
  Users,
  Search,
  CheckCircle2,
  Clock,
  CircleDashed,
  Trash2,
  Edit2,
  AlertCircle,
  MoreVertical,
  Building,
  UserCheck
} from 'lucide-react';

const COLUMNS = [
  { id: 'pending', label: 'Pending', icon: CircleDashed, color: '#f59e0b', badgeClass: 'badge-pending' },
  { id: 'in_progress', label: 'In Progress', icon: Clock, color: '#06b6d4', badgeClass: 'badge-in_progress' },
  { id: 'review', label: 'Review', icon: AlertCircle, color: '#8b5cf6', badgeClass: 'badge-review' },
  { id: 'completed', label: 'Completed', icon: CheckCircle2, color: '#10b981', badgeClass: 'badge-completed' },
];

export function ProjectsKanbanView() {
  const { user } = useAuth();
  const toast = useToast();

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [tenantUsers, setTenantUsers] = useState([]);
  const [projectMembers, setProjectMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  // Modals state
  const [showNewProjectModal, setShowNewProjectModal] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [creatingProject, setCreatingProject] = useState(false);

  const [showMembersModal, setShowMembersModal] = useState(false);
  const [showTaskModal, setShowTaskModal] = useState(false);
  const [editingTask, setEditingTask] = useState(null);

  // Fetch initial data
  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [projectsData, tasksData, usersData] = await Promise.all([
        api.projects.list(),
        api.tasks.list(),
        api.users.list().catch(() => []),
      ]);

      setProjects(projectsData || []);
      setTasks(tasksData || []);
      setTenantUsers(usersData || []);

      if (projectsData && projectsData.length > 0) {
        setSelectedProjectId((prev) => {
          if (prev && projectsData.some((p) => p.id === prev)) {
            return prev;
          }
          return projectsData[0].id;
        });
      } else {
        setSelectedProjectId(null);
      }
    } catch (err) {
      toast.error('Failed to load workspace: ' + err.message);
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Load project members when selected project changes
  const loadProjectMembers = useCallback(async () => {
    if (!selectedProjectId) {
      setProjectMembers([]);
      return;
    }
    try {
      const members = await api.projects.getMembers(selectedProjectId);
      setProjectMembers(members || []);
    } catch (err) {
      console.error('Failed to fetch members:', err);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    loadProjectMembers();
  }, [loadProjectMembers]);

  // Active project
  const selectedProject = useMemo(() => {
    return projects.find((p) => p.id === selectedProjectId) || null;
  }, [projects, selectedProjectId]);

  // Filter tasks for the selected project
  const projectTasks = useMemo(() => {
    if (!selectedProjectId) return [];
    return tasks.filter((t) => {
      const matchesProject = t.project_id === selectedProjectId;
      const matchesSearch = !searchQuery || t.title.toLowerCase().includes(searchQuery.toLowerCase());
      return matchesProject && matchesSearch;
    });
  }, [tasks, selectedProjectId, searchQuery]);

  // Create Project
  const handleCreateProject = async (e) => {
    e.preventDefault();
    if (!newProjectName.trim()) {
      toast.error('Project name is required');
      return;
    }

    setCreatingProject(true);
    try {
      const created = await api.projects.create(newProjectName.trim());
      toast.success(`Project "${created.name}" created!`);
      setNewProjectName('');
      setShowNewProjectModal(false);
      await loadData();
      setSelectedProjectId(created.id);
    } catch (err) {
      toast.error(err.message || 'Failed to create project');
    } finally {
      setCreatingProject(false);
    }
  };

  // Change task status
  const handleStatusChange = async (task, newStatus) => {
    try {
      await api.tasks.update(task.id, {
        title: task.title,
        status: newStatus,
        assignee_id: task.assignee_id,
      });
      toast.success(`Moved to ${newStatus}`);
      // Refresh tasks
      const updated = await api.tasks.list();
      setTasks(updated || []);
    } catch (err) {
      toast.error(err.message || 'Failed to update task status');
    }
  };

  // Delete task
  const handleDeleteTask = async (taskId) => {
    if (!confirm('Are you sure you want to delete this task?')) return;
    try {
      await api.tasks.delete(taskId);
      toast.success('Task deleted');
      const updated = await api.tasks.list();
      setTasks(updated || []);
    } catch (err) {
      toast.error(err.message || 'Failed to delete task. You might not have manager/admin role.');
    }
  };

  const getUserEmail = (userId) => {
    if (!userId) return null;
    const u = tenantUsers.find((user) => user.id === userId);
    return u ? u.email : `${userId.substring(0, 8)}...`;
  };

  return (
    <div style={{ maxWidth: '1400px', margin: '0 auto', padding: '1.5rem' }}>
      {/* Top project navigation & actions */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          flexWrap: 'wrap',
          marginBottom: '1.5rem',
        }}
      >
        {/* Project Selector tabs */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {projects.map((p) => {
            const isSelected = p.id === selectedProjectId;
            return (
              <button
                key={p.id}
                onClick={() => setSelectedProjectId(p.id)}
                className="btn btn-sm"
                style={{
                  background: isSelected ? 'var(--primary)' : 'var(--bg-input)',
                  color: isSelected ? '#fff' : 'var(--text-secondary)',
                  border: isSelected ? '1px solid var(--primary-hover)' : '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-full)',
                  padding: '0.45rem 1rem',
                }}
              >
                {p.name}
              </button>
            );
          })}

          <button
            onClick={() => setShowNewProjectModal(true)}
            className="btn btn-secondary btn-sm"
            style={{ borderRadius: 'var(--radius-full)' }}
          >
            <Plus size={14} /> New Project
          </button>
        </div>

        {/* Search input */}
        <div style={{ position: 'relative', minWidth: '240px' }}>
          <Search
            size={16}
            style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }}
          />
          <input
            type="text"
            className="form-input"
            placeholder="Search tasks..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ paddingLeft: '32px', height: '36px', fontSize: '0.85rem' }}
          />
        </div>
      </div>

      {/* Selected Project Header Bar */}
      {selectedProject ? (
        <div
          className="glass-panel"
          style={{
            padding: '1.25rem 1.5rem',
            marginBottom: '1.75rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
            flexWrap: 'wrap',
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <h2 style={{ fontSize: '1.4rem', fontWeight: 800, color: '#fff' }}>
                {selectedProject.name}
              </h2>
              <span className="code-tag">ID: {selectedProject.id.substring(0, 8)}...</span>
            </div>
            <p style={{ fontSize: '0.825rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
              Isolated tenant project with Row-Level Security
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <button
              onClick={() => setShowMembersModal(true)}
              className="btn btn-secondary btn-sm"
            >
              <Users size={15} />
              <span>Members ({projectMembers.length})</span>
            </button>

            <button
              onClick={() => {
                setEditingTask(null);
                setShowTaskModal(true);
              }}
              className="btn btn-primary btn-sm"
            >
              <Plus size={15} /> Add Task
            </button>
          </div>
        </div>
      ) : (
        <div
          className="glass-panel"
          style={{
            padding: '3rem 2rem',
            textAlign: 'center',
            marginBottom: '2rem',
          }}
        >
          <Building size={48} color="#6366f1" style={{ margin: '0 auto 1rem auto', opacity: 0.8 }} />
          <h3 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#fff', marginBottom: '0.5rem' }}>
            No Projects in this Tenant Yet
          </h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', maxWidth: '420px', margin: '0 auto 1.5rem auto' }}>
            Get started by creating your first project. All tasks and memberships will be securely bound to your tenant.
          </p>
          <button
            onClick={() => setShowNewProjectModal(true)}
            className="btn btn-primary"
          >
            <FolderPlus size={16} /> Create First Project
          </button>
        </div>
      )}

      {/* Kanban Board Columns */}
      {selectedProject && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
            gap: '1.25rem',
            alignItems: 'start',
          }}
        >
          {COLUMNS.map((col) => {
            const Icon = col.icon;
            const colTasks = projectTasks.filter((t) => {
              if (col.id === 'pending') return !t.status || t.status === 'pending';
              return t.status === col.id;
            });

            return (
              <div
                key={col.id}
                style={{
                  background: 'var(--bg-secondary)',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-lg)',
                  padding: '1rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.85rem',
                  minHeight: '380px',
                }}
              >
                {/* Column header */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    paddingBottom: '0.5rem',
                    borderBottom: '1px solid var(--border-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Icon size={16} color={col.color} />
                    <span style={{ fontWeight: 700, fontSize: '0.9rem', color: '#fff' }}>
                      {col.label}
                    </span>
                  </div>
                  <span
                    style={{
                      background: 'rgba(255, 255, 255, 0.08)',
                      padding: '0.15rem 0.55rem',
                      borderRadius: 'var(--radius-full)',
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      color: col.color,
                    }}
                  >
                    {colTasks.length}
                  </span>
                </div>

                {/* Column task cards */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {colTasks.map((task) => {
                    const assigneeEmail = getUserEmail(task.assignee_id);
                    return (
                      <div
                        key={task.id}
                        className="interactive-card"
                        style={{
                          background: 'var(--bg-input)',
                          border: '1px solid var(--border-subtle)',
                          borderRadius: 'var(--radius-md)',
                          padding: '0.85rem',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '0.65rem',
                        }}
                      >
                        {/* Task Title */}
                        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem' }}>
                          <span style={{ fontWeight: 600, fontSize: '0.875rem', color: 'var(--text-primary)', wordBreak: 'break-word' }}>
                            {task.title}
                          </span>
                          <div style={{ display: 'flex', gap: '0.2rem' }}>
                            <button
                              onClick={() => {
                                setEditingTask(task);
                                setShowTaskModal(true);
                              }}
                              className="btn btn-ghost btn-sm btn-icon"
                              title="Edit task"
                              style={{ padding: '3px' }}
                            >
                              <Edit2 size={13} />
                            </button>
                            <button
                              onClick={() => handleDeleteTask(task.id)}
                              className="btn btn-ghost btn-sm btn-icon"
                              title="Delete task (Requires Manager/Admin)"
                              style={{ padding: '3px', color: '#fb7185' }}
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        </div>

                        {/* Assignee & Move status */}
                        <div
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            borderTop: '1px solid rgba(255, 255, 255, 0.05)',
                            paddingTop: '0.5rem',
                            marginTop: '0.25rem',
                            gap: '0.5rem',
                          }}
                        >
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', overflow: 'hidden' }}>
                            {assigneeEmail ? (
                              <div
                                style={{
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '0.3rem',
                                  background: 'rgba(255, 255, 255, 0.05)',
                                  padding: '0.15rem 0.45rem',
                                  borderRadius: 'var(--radius-sm)',
                                  fontSize: '0.725rem',
                                  color: 'var(--text-secondary)',
                                  maxWidth: '130px',
                                  overflow: 'hidden',
                                  textOverflow: 'ellipsis',
                                  whiteSpace: 'nowrap',
                                }}
                                title={`Assigned to ${assigneeEmail}`}
                              >
                                <UserCheck size={12} color="#06b6d4" />
                                <span>{assigneeEmail}</span>
                              </div>
                            ) : (
                              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                                Unassigned
                              </span>
                            )}
                          </div>

                          {/* Quick move dropdown */}
                          <select
                            value={task.status || 'pending'}
                            onChange={(e) => handleStatusChange(task, e.target.value)}
                            style={{
                              background: 'transparent',
                              border: '1px solid var(--border-subtle)',
                              borderRadius: 'var(--radius-sm)',
                              color: 'var(--text-secondary)',
                              fontSize: '0.725rem',
                              padding: '2px 4px',
                              cursor: 'pointer',
                            }}
                          >
                            <option value="pending">Pending</option>
                            <option value="in_progress">In Progress</option>
                            <option value="review">Review</option>
                            <option value="completed">Completed</option>
                          </select>
                        </div>
                      </div>
                    );
                  })}

                  {colTasks.length === 0 && (
                    <div
                      style={{
                        padding: '1.5rem',
                        textAlign: 'center',
                        color: 'var(--text-muted)',
                        fontSize: '0.8rem',
                        border: '1px dashed var(--border-subtle)',
                        borderRadius: 'var(--radius-md)',
                      }}
                    >
                      No tasks
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* New Project Modal */}
      {showNewProjectModal && (
        <div className="modal-overlay" onClick={() => setShowNewProjectModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '420px' }}>
            <div className="modal-header">
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#fff' }}>Create New Project</h3>
              <button onClick={() => setShowNewProjectModal(false)} className="btn btn-ghost btn-sm btn-icon">
                <Trash2 size={0} />
              </button>
            </div>
            <form onSubmit={handleCreateProject}>
              <div className="modal-body">
                <div className="form-group">
                  <label className="form-label">Project Name</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Mobile App Backend"
                    value={newProjectName}
                    onChange={(e) => setNewProjectName(e.target.value)}
                    autoFocus
                    required
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  onClick={() => setShowNewProjectModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm"
                  disabled={creatingProject}
                >
                  {creatingProject ? 'Creating...' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Members Modal */}
      {showMembersModal && selectedProject && (
        <ManageMembersModal
          project={selectedProject}
          tenantUsers={tenantUsers}
          onClose={() => setShowMembersModal(false)}
          onMembersUpdated={() => {
            loadProjectMembers();
            loadData();
          }}
        />
      )}

      {/* Task Modal (Create / Edit) */}
      {showTaskModal && (
        <CreateTaskModal
          project={selectedProject}
          projects={projects}
          projectMembers={projectMembers}
          tenantUsers={tenantUsers}
          initialTask={editingTask}
          onClose={() => {
            setShowTaskModal(false);
            setEditingTask(null);
          }}
          onTaskSaved={loadData}
        />
      )}
    </div>
  );
}
