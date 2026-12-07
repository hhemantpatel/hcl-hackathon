import { createContext, useContext, useState, type ReactNode } from 'react';

interface AuthContextType {
  token: string | null;
  email: string | null;
  returnTo: string | null;
  setReturnTo: (path: string | null) => void;
  loginSuccess: (token: string, email: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(localStorage.getItem('ss_token'));
  const [email, setEmail] = useState<string | null>(localStorage.getItem('ss_email'));
  const [returnTo, setReturnTo] = useState<string | null>(null);

  const loginSuccess = (newToken: string, newEmail: string) => {
    localStorage.setItem('ss_token', newToken);
    localStorage.setItem('ss_email', newEmail);
    setToken(newToken);
    setEmail(newEmail);
  };

  const logout = () => {
    localStorage.removeItem('ss_token');
    localStorage.removeItem('ss_email');
    setToken(null);
    setEmail(null);
  };

  return (
    <AuthContext.Provider value={{ token, email, returnTo, setReturnTo, loginSuccess, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
