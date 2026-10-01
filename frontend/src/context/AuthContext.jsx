// frontend/src/context/AuthContext.jsx
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [tenantId, setTenantId] = useState(localStorage.getItem('tenant_id') || '');
  const [token, setToken] = useState(localStorage.getItem('access_token') || null);
  const [loading, setLoading] = useState(true);

  const fetchCurrentUser = useCallback(async () => {
    try {
      const userData = await api.auth.getMe();
      setUser(userData);
      if (userData.tenant_id) {
        setTenantId(userData.tenant_id);
        localStorage.setItem('tenant_id', userData.tenant_id);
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
    if (token) {
      fetchCurrentUser();
    } else {
      setLoading(false);
    }
  }, [token, fetchCurrentUser]);

  const login = async (email, password, tId) => {
    const data = await api.auth.login(email, password, tId);
    const accessToken = data.access_token;
    localStorage.setItem('access_token', accessToken);
    localStorage.setItem('tenant_id', tId);
    setToken(accessToken);
    setTenantId(tId);

    const currentUser = await api.auth.getMe();
    setUser(currentUser);
    return currentUser;
  };

  const register = async (email, password, tId) => {
    const newUser = await api.auth.register(email, password, tId);
    // After register, automatically log in
    return await login(email, password, tId);
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('tenant_id');
    setToken(null);
    setUser(null);
    setTenantId('');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        tenantId,
        token,
        loading,
        login,
        register,
        logout,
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
