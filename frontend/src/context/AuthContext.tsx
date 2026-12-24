import { createContext, useState, useEffect, type ReactNode } from "react";
import { signIn, type User, type Session } from "../services/authService";
import { setSession } from "../services/api";
interface AuthState {
  expired: boolean;
  user: User | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  update: (user: User) => void;
}
export const AuthContext = createContext<AuthState | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, set] = useState<Session | null>(null),
    [isLoading, busy] = useState(false);
  function logout() {
    setExpired(false);
    setSession(null);
    set(null);
  }
  const [expired, setExpired] = useState(false);
  function expire() {
    logout();
    setExpired(true);
  }
  async function login(email: string, password: string) {
    busy(true);
    try {
      const { data } = await signIn(email, password);
      setExpired(false);
      setSession(data.access_token, expire);
      set(data);
    } finally {
      busy(false);
    }
  }
  useEffect(() => {
    if (!session) return;
    const timer = setTimeout(expire, session.expires_in * 1000);
    return () => clearTimeout(timer);
  }, [session?.access_token]);
  function update(user: User) {
    set((old) => (old?.user.id === user.id ? { ...old, user } : old));
  }
  return (
    <AuthContext.Provider
      value={{
        expired,
        user: session?.user ?? null,
        accessToken: session?.access_token ?? null,
        isAuthenticated: !!session,
        isLoading,
        login,
        logout,
        update,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
