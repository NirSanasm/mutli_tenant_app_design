// frontend/src/services/api.js
import { getActiveSubdomain } from '../utils/subdomain';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function request(endpoint, options = {}) {
  const token = localStorage.getItem('access_token');
  const headers = {
    ...options.headers,
  };

  const activeSubdomain = getActiveSubdomain();
  if (activeSubdomain && !headers['X-Tenant-Slug']) {
    headers['X-Tenant-Slug'] = activeSubdomain;
  }

  if (token && !headers['Authorization']) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let body = options.body;
  if (body && typeof body === 'object' && !(body instanceof FormData) && !(body instanceof URLSearchParams)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
    body,
  });

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get('content-type');
  const isJson = contentType && contentType.includes('application/json');
  const data = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const detail = (data && data.detail) ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : 'Request failed';
    throw new ApiError(detail, response.status, data);
  }

  return data;
}

export const api = {
  // Authentication
  auth: {
    login: async (email, password, subdomain = null, tenantId = null) => {
      const params = new URLSearchParams();
      params.append('username', email);
      params.append('password', password);
      
      const slug = subdomain || getActiveSubdomain();
      if (slug) {
        params.append('subdomain', slug);
      }
      if (tenantId) {
        params.append('tenant_id', tenantId);
      }

      const data = await request('/token', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: params,
      });
      return data;
    },

    register: async (arg1, arg2, arg3, arg4) => {
      // Support object payload or positional parameters:
      // register({ email, password, tenantName, subdomain, tenantId }) OR
      // register(email, password, tenantId, tenantName)
      let payload = {};
      if (typeof arg1 === 'object' && arg1 !== null) {
        payload = {
          email: arg1.email,
          password: arg1.password,
          tenant_name: arg1.tenantName || arg1.tenant_name,
          subdomain: arg1.subdomain || undefined,
          tenant_id: arg1.tenantId || arg1.tenant_id || undefined,
        };
      } else {
        payload = {
          email: arg1,
          password: arg2,
          tenant_id: arg3 || undefined,
          tenant_name: arg4 || (arg3 ? `Tenant-${String(arg3).substring(0, 8)}` : 'My Organization'),
        };
      }

      return request('/register', {
        method: 'POST',
        body: payload,
      });
    },

    getMe: async () => {
      return request('/users/me');
    },
  },

  // Tenants & Subdomain resolution
  tenants: {
    getBySubdomain: async (subdomain) => {
      return request(`/tenants/by-subdomain/${encodeURIComponent(subdomain)}`);
    },

    checkAvailability: async (subdomain) => {
      return request(`/tenants/check-subdomain/${encodeURIComponent(subdomain)}`);
    },
  },

  // Users in current Tenant
  users: {
    list: async () => {
      return request('/users');
    },
  },

  // Projects
  projects: {
    list: async () => {
      return request('/projects');
    },

    get: async (projectId) => {
      return request(`/projects/${projectId}`);
    },

    create: async (name) => {
      return request(`/create_project?name=${encodeURIComponent(name)}`, {
        method: 'POST',
      });
    },

    getMembers: async (projectId) => {
      return request(`/projects/${projectId}/members`);
    },

    addMember: async (projectId, userId, role = 'member') => {
      return request('/project_members', {
        method: 'POST',
        body: {
          project_id: projectId,
          user_id: userId,
          role,
        },
      });
    },

    updateMemberRole: async (memberId, role) => {
      return request(`/project_members/${memberId}`, {
        method: 'PUT',
        body: { role },
      });
    },

    removeMember: async (memberId) => {
      return request(`/project_members/${memberId}`, {
        method: 'DELETE',
      });
    },
  },

  // Tasks
  tasks: {
    list: async () => {
      return request('/tasks');
    },

    get: async (taskId) => {
      return request(`/tasks/${taskId}`);
    },

    create: async (title, projectId, assigneeId = null) => {
      return request('/tasks', {
        method: 'POST',
        body: {
          title,
          project_id: projectId,
          assignee_id: assigneeId || null,
        },
      });
    },

    update: async (taskId, updates) => {
      return request(`/tasks/${taskId}`, {
        method: 'PUT',
        body: updates,
      });
    },

    delete: async (taskId) => {
      return request(`/tasks/${taskId}`, {
        method: 'DELETE',
      });
    },
  },

  // Invitations
  invitations: {
    invite: async (email, tenantRole = 'not_admin') => {
      return request('/invitations', {
        method: 'POST',
        body: {
          email,
          tenant_role: tenantRole,
        },
      });
    },

    accept: async (token, password) => {
      return request('/invitation/accept', {
        method: 'POST',
        body: {
          token,
          password,
        },
      });
    },
  },
};
