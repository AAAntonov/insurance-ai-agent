import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import * as authApi from "@/api/auth";
import {
  SESSION_TOKEN_KEY,
  canAccessSection,
  NAV_SECTIONS,
  type NavSection,
  type UserPublic,
} from "@/types/auth";

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  login: (userId: string) => Promise<void>;
  logout: () => Promise<void>;
  visibleSections: NavSection[];
  activeSection: string;
  setActiveSection: (sectionId: string) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeSection, setActiveSection] = useState("chat");

  const restoreSession = useCallback(async () => {
    const token = localStorage.getItem(SESSION_TOKEN_KEY);
    if (!token) {
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.fetchMe();
      setUser(me);
    } catch {
      localStorage.removeItem(SESSION_TOKEN_KEY);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  const visibleSections = useMemo(() => {
    if (!user) return [];
    return NAV_SECTIONS.filter((section) => canAccessSection(user.role, section));
  }, [user]);

  useEffect(() => {
    if (visibleSections.length > 0 && !visibleSections.some((s) => s.id === activeSection)) {
      setActiveSection(visibleSections[0].id);
    }
  }, [visibleSections, activeSection]);

  const login = useCallback(async (userId: string) => {
    const response = await authApi.login(userId);
    localStorage.setItem(SESSION_TOKEN_KEY, response.session_token);
    setUser(response.user);
    const sections = NAV_SECTIONS.filter((s) => canAccessSection(response.user.role, s));
    if (sections.length > 0) {
      setActiveSection(sections[0].id);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      localStorage.removeItem(SESSION_TOKEN_KEY);
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      login,
      logout,
      visibleSections,
      activeSection,
      setActiveSection,
    }),
    [user, loading, login, logout, visibleSections, activeSection]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
