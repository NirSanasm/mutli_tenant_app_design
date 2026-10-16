// frontend/src/context/AuthContext.jsx
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import {
  getActiveSubdomain,
  setActiveSubdomain,
  getSubdomainFromUrl,
} from '../utils/subdomain';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [tenantId, setTenantId] = useState(localStorage.getItem('tenant_id') || '');
  const [subdomain, setSubdomain] = useState(getActiveSubdomain());
  const [tenantInfo, setTenantInfo] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('access_token') || null);
  const [loading, setLoading] = useState(true);

  // Load public organization details if a subdomain is detected
  const loadTenantInfo = useCallback(async (slug) => {
    if (!slug) {
      setTenantInfo(null);
      return null;
    }
    try {
      const data = await api.tenants.getBySubdomain(slug);
      setTenantInfo(data);
      if (data.id) {
        setTenantId(data.id);
        localStorage.setItem('tenant_id', data.id);
      }
      return data;
    } catch (err) {
      console.warn(`Could not resolve organization for subdomain '${slug}':`, err.message);
      setTenantInfo(null);
      return null;
    }
  }, []);

  const fetchCurrentUser = useCallback(async () => {
    try {
      const userData = await api.auth.getMe();
      setUser(userData);
      if (userData.tenant_id) {
        setTenantId(userData.tenant_id);
        localStorage.setItem('tenant_id', userData.tenant_id);
      }
      if (userData.tenant_subdomain) {
        setSubdomain(userData.tenant_subdomain);
        setActiveSubdomain(userData.tenant_subdomain);
      }
      return userData;
    } catch (err) {
      console.error('Failed to restore user session:', err);
      logout();
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const currentSlug = getActiveSubdomain();
    if (currentSlug) {
      setSubdomain(currentSlug);
      loadTenantInfo(currentSlug);
    }

    if (token) {
      fetchCurrentUser();
    } else {
      setLoading(false);
    }
  }, [token, fetchCurrentUser, loadTenantInfo]);

  const login = async (email, password, targetSubdomain = null) => {
    const activeSlug = targetSubdomain || subdomain || getActiveSubdomain();
    const data = await api.auth.login(email, password, activeSlug);
    const accessToken = data.access_token;
    localStorage.setItem('access_token', accessToken);
    setToken(accessToken);

    if (activeSlug) {
      setSubdomain(activeSlug);
      setActiveSubdomain(activeSlug);
      await loadTenantInfo(activeSlug);
    }

    const currentUser = await api.auth.getMe();
    setUser(currentUser);
    if (currentUser.tenant_id) {
      setTenantId(currentUser.tenant_id);
      localStorage.setItem('tenant_id', currentUser.tenant_id);
    }
    return currentUser;
  };

  const register = async (registerData) => {
    // registerData can be { email, password, organizationName, subdomain }
    // or legacy (email, password, tenantId, tenantName)
    let res;
    let targetSlug = '';

    if (typeof registerData === 'object') {
      res = await api.auth.register({
        email: registerData.email,
        password: registerData.password,
        tenantName: registerData.organizationName || registerData.tenantName || registerData.tenant_name,
        subdomain: registerData.subdomain,
      });
      targetSlug = res.tenant_subdomain || registerData.subdomain;
    } else {
      const email = arguments[0];
      const password = arguments[1];
      const tId = arguments[2];
      const tName = arguments[3];
      res = await api.auth.register(email, password, tId, tName);
      targetSlug = res.tenant_subdomain;
    }

    if (targetSlug) {
      setSubdomain(targetSlug);
      setActiveSubdomain(targetSlug);
    }

    // Automatically log in after registration
    const userEmail = typeof registerData === 'object' ? registerData.email : arguments[0];
    const userPass = typeof registerData === 'object' ? registerData.password : arguments[1];
    return await login(userEmail, userPass, targetSlug);
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('tenant_id');
    setToken(null);
    setUser(null);
    // Don't wipe tenant_subdomain if accessed via URL subdomain
    if (!getSubdomainFromUrl()) {
      setActiveSubdomain('');
      setSubdomain('');
      setTenantInfo(null);
    }
  };

  const changeSubdomain = async (newSlug) => {
    setSubdomain(newSlug);
    setActiveSubdomain(newSlug);
    return await loadTenantInfo(newSlug);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        tenantId,
        subdomain,
        tenantInfo,
        token,
        loading,
        login,
        register,
        logout,
        changeSubdomain,
        refreshTenant: () => loadTenantInfo(subdomain),
        refreshUser: fetchCurrentUser,
        isAuthenticated: !!user && !!token,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
