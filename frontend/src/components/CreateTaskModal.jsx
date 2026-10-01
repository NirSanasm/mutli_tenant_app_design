// frontend/src/components/CreateTaskModal.jsx
import React, { useState } from 'react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { X, Plus, Save } from 'lucide-react';

export function CreateTaskModal({ project, projects, projectMembers, tenantUsers, initialTask = null, onClose, onTaskSaved }) {
  const toast = useToast();
  const isEditing = !!initialTask;

  const [title, setTitle] = useState(initialTask ? initialTask.title : '');
  const [projectId, setProjectId] = useState(initialTask ? initialTask.project_id : (project?.id || (projects[0]?.id || '')));
  const [assigneeId, setAssigneeId] = useState(initialTask ? (initialTask.assignee_id || '') : '');
  const [status, setStatus] = useState(initialTask ? initialTask.status : 'pending');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!title.trim()) {
      toast.error('Task title is required');
      return;
    }
    if (!projectId) {
      toast.error('Please select a project');
      return;
    }

    setLoading(true);
    try {
      if (isEditing) {
        await api.tasks.update(initialTask.id, {
          title,
          status,
          assignee_id: assigneeId || null,
        });
        toast.success('Task updated successfully');
      } else {
        await api.tasks.create(title, projectId, assigneeId || null);
        toast.success('Task created successfully');
      }
      if (onTaskSaved) onTaskSaved();
      onClose();
    } catch (err) {
      toast.error(err.message || 'Failed to save task');
    } finally {
      setLoading(false);
    }
  };

  const getUserEmail = (userId) => {
    const u = tenantUsers.find((user) => user.id === userId);
    return u ? u.email : userId;
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '480px' }}>
        <div className="modal-header">
          <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#fff' }}>
            {isEditing ? 'Edit Task' : 'Create New Task'}
          </h3>
          <button onClick={onClose} className="btn btn-ghost btn-sm btn-icon">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label className="form-label">Task Title</label>
              <input
                type="text"
                className="form-input"
                placeholder="e.g. Implement tenant database migrations"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                autoFocus
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">Project</label>
              <select
                className="form-select"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                disabled={isEditing}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Assignee</label>
              <select
                className="form-select"
                value={assigneeId}
                onChange={(e) => setAssigneeId(e.target.value)}
              >
                <option value="">Unassigned</option>
                {/* Prefer project members if available, or tenant users */}
                {projectMembers && projectMembers.length > 0
                  ? projectMembers.map((m) => (
                      <option key={m.user_id} value={m.user_id}>
                        {getUserEmail(m.user_id)} ({m.role})
                      </option>
                    ))
                  : tenantUsers.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.email}
                      </option>
                    ))}
              </select>
              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                Note: In PostgreSQL RLS, only members of the project can be assigned tasks.
              </span>
            </div>

            {isEditing && (
              <div className="form-group">
                <label className="form-label">Status</label>
                <select
                  className="form-select"
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="review">Review</option>
                  <option value="completed">Completed</option>
                </select>
              </div>
            )}
          </div>

          <div className="modal-footer">
            <button type="button" onClick={onClose} className="btn btn-secondary btn-sm">
              Cancel
            </button>
            <button type="submit" className="btn btn-primary btn-sm" disabled={loading}>
              {loading ? (
                'Saving...'
              ) : isEditing ? (
                <>
                  <Save size={15} /> Save Changes
                </>
              ) : (
                <>
                  <Plus size={15} /> Create Task
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
