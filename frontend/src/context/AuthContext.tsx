import React, { createContext, useContext, useEffect, useState } from 'react';
import { fetchProfile, loginUser, registerUser } from '../services/api';
import type { UserProfile } from '../types';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: false,
  login: async () => {},
  register: async () => {},
  logout: () => {},
});

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(!!localStorage.getItem('pdfmp_auth_token'));

  useEffect(() => {
    const tok = localStorage.getItem('pdfmp_auth_token');
    if (!tok) return;
    fetchProfile()
      .then((u) => setUser(u))
      .catch(() => localStorage.removeItem('pdfmp_auth_token'))
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await loginUser(email, password);
    localStorage.setItem('pdfmp_auth_token', res.access_token);
    setUser(res.user);
  };

  const register = async (email: string, password: string, fullName: string) => {
    const res = await registerUser(email, password, fullName);
    localStorage.setItem('pdfmp_auth_token', res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    localStorage.removeItem('pdfmp_auth_token');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);

