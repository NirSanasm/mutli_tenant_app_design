// frontend/src/components/ManageMembersModal.jsx
import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import { X, UserPlus, Trash2, Shield, User, Crown, AlertCircle } from 'lucide-react';

export function ManageMembersModal({ project, tenantUsers, onClose, onMembersUpdated }) {
  const toast = useToast();
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedUserId, setSelectedUserId] = useState('');
  const [selectedRole, setSelectedRole] = useState('member');
  const [actionLoading, setActionLoading] = useState(false);

  const fetchMembers = useCallback(async () => {
    if (!project?.id) return;
    setLoading(true);
    try {
      const data = await api.projects.getMembers(project.id);
      setMembers(data || []);
    } catch (err) {
      toast.error('Failed to load project members: ' + err.message);
    } finally {
      setLoading(false);
    }
  }, [project?.id, toast]);

  useEffect(() => {
    fetchMembers();
  }, [fetchMembers]);

  const handleAddMember = async (e) => {
    e.preventDefault();
    if (!selectedUserId) {
      toast.error('Please select a user to add');
      return;
    }

    setActionLoading(true);
    try {
      await api.projects.addMember(project.id, selectedUserId, selectedRole);
      toast.success('Member added to project');
      setSelectedUserId('');
      await fetchMembers();
      if (onMembersUpdated) onMembersUpdated();
    } catch (err) {
      toast.error(err.message || 'Failed to add member');
    } finally {
      setActionLoading(false);
    }
  };

  const handleUpdateRole = async (memberId, newRole) => {
    try {
      await api.projects.updateMemberRole(memberId, newRole);
      toast.success(`Role updated to ${newRole}`);
      await fetchMembers();
      if (onMembersUpdated) onMembersUpdated();
    } catch (err) {
      toast.error(err.message || 'Failed to update role');
    }
  };

  const handleRemoveMember = async (memberId, memberRole) => {
    if (memberRole === 'admin') {
      toast.error('Project admins cannot be removed');
      return;
    }
    if (!confirm('Are you sure you want to remove this member?')) return;

    try {
      await api.projects.removeMember(memberId);
      toast.success('Member removed');
      await fetchMembers();
      if (onMembersUpdated) onMembersUpdated();
    } catch (err) {
      toast.error(err.message || 'Failed to remove member');
    }
  };

  // Find user email helper
  const getUserEmail = (userId) => {
    const u = tenantUsers.find((user) => user.id === userId);
    return u ? u.email : userId;
  };

  // Filter out tenant users who are already members
  const memberUserIds = new Set(members.map((m) => m.user_id));
  const availableUsers = tenantUsers.filter((u) => !memberUserIds.has(u.id));

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '600px' }}>
        <div className="modal-header">
          <div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#fff' }}>
              Project Members
            </h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
              Managing access for <strong style={{ color: '#fff' }}>{project.name}</strong>
            </p>
          </div>
          <button onClick={onClose} className="btn btn-ghost btn-sm btn-icon">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          {/* Add member form */}
          <form
            onSubmit={handleAddMember}
            style={{
              display: 'flex',
              gap: '0.5rem',
              alignItems: 'flex-end',
              marginBottom: '1.5rem',
              padding: '1rem',
              background: 'var(--bg-input)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)',
              flexWrap: 'wrap',
            }}
          >
            <div style={{ flex: '2 1 200px' }}>
              <label className="form-label" style={{ marginBottom: '0.35rem' }}>
                Select Tenant User
              </label>
              <select
                className="form-select"
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                disabled={availableUsers.length === 0}
              >
                <option value="">
                  {availableUsers.length === 0
                    ? 'All tenant users are already members'
                    : '-- Select a user --'}
                </option>
                {availableUsers.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.email}
                  </option>
                ))}
              </select>
            </div>

            <div style={{ flex: '1 1 120px' }}>
              <label className="form-label" style={{ marginBottom: '0.35rem' }}>
                Project Role
              </label>
              <select
                className="form-select"
                value={selectedRole}
                onChange={(e) => setSelectedRole(e.target.value)}
              >
                <option value="member">Member</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-sm"
              disabled={actionLoading || !selectedUserId}
              style={{ height: '38px', minWidth: '100px' }}
            >
              <UserPlus size={15} /> Add
            </button>
          </form>

          {/* Members list */}
          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.75rem' }}>
            Current Members ({members.length})
          </h4>

          {loading ? (
            <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
              Loading members...
            </div>
          ) : members.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
              No members found in this project.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {members.map((member) => (
                <div
                  key={member.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '0.75rem 1rem',
                    background: 'rgba(255, 255, 255, 0.02)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-md)',
                    gap: '0.75rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                    <div
                      style={{
                        width: '32px',
                        height: '32px',
                        borderRadius: 'var(--radius-full)',
                        background:
                          member.role === 'admin'
                            ? 'linear-gradient(135deg, #ec4899, #8b5cf6)'
                            : member.role === 'manager'
                            ? 'linear-gradient(135deg, #06b6d4, #3b82f6)'
                            : 'rgba(255, 255, 255, 0.1)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '0.8rem',
                        fontWeight: 700,
                        color: '#fff',
                      }}
                    >
                      {getUserEmail(member.user_id).charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <div style={{ fontSize: '0.875rem', fontWeight: 600, color: '#fff' }}>
                        {getUserEmail(member.user_id)}
                      </div>
                      <div style={{ fontSize: '0.725rem', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)' }}>
                        User ID: {member.user_id.substring(0, 8)}...
                      </div>
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <select
                      className="form-select"
                      value={member.role}
                      onChange={(e) => handleUpdateRole(member.id, e.target.value)}
                      style={{
                        padding: '0.25rem 0.6rem',
                        fontSize: '0.775rem',
                        width: 'auto',
                        height: '32px',
                      }}
                    >
                      <option value="member">Member</option>
                      <option value="manager">Manager</option>
                      <option value="admin">Admin</option>
                    </select>

                    <button
                      onClick={() => handleRemoveMember(member.id, member.role)}
                      className="btn btn-danger btn-sm btn-icon"
                      title={member.role === 'admin' ? 'Admins cannot be removed' : 'Remove member'}
                      disabled={member.role === 'admin'}
                      style={{ height: '32px', width: '32px' }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button onClick={onClose} className="btn btn-secondary btn-sm">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
