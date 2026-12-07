import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, getToken, setToken } from "./api";
import type { AuthResponse, User, Vehicle } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
  }) => Promise<User>;
  logout: () => void;
  refresh: () => Promise<void>;
  addVehicle: (payload: {
    plate: string;
    brand: string;
    model?: string;
    vehicle_type: string;
    is_default?: boolean;
  }) => Promise<Vehicle>;
  removeVehicle: (id: number) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!getToken()) {
      setUser(null);
      return;
    }
    try {
      const me = await api.get<User>("/api/auth/me");
      setUser(me);
    } catch {
      setToken(null);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoading(false));
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await api.post<AuthResponse>("/api/auth/login", { email, password });
    setToken(response.access_token);
    setUser(response.user);
    return response.user;
  }, []);

  const register = useCallback(
    async (payload: { email: string; password: string; full_name: string; phone?: string }) => {
      const response = await api.post<AuthResponse>("/api/auth/register", payload);
      setToken(response.access_token);
      setUser(response.user);
      return response.user;
    },
    []
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const addVehicle = useCallback(
    async (payload: {
      plate: string;
      brand: string;
      model?: string;
      vehicle_type: string;
      is_default?: boolean;
    }) => {
      const vehicle = await api.post<Vehicle>("/api/auth/me/vehicles", payload);
      await refresh();
      return vehicle;
    },
    [refresh]
  );

  const removeVehicle = useCallback(
    async (id: number) => {
      await api.delete<void>(`/api/auth/me/vehicles/${id}`);
      await refresh();
    },
    [refresh]
  );

  const value = useMemo(
    () => ({ user, loading, login, register, logout, refresh, addVehicle, removeVehicle }),
    [user, loading, login, register, logout, refresh, addVehicle, removeVehicle]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
