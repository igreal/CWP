
import { createContext, useContext, useEffect, useRef, useState, ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { User, MyAccess } from '../types';
import { apiService, consumeOAuthHashTokens } from '../services/api';

interface AuthContextType {
  user: User | null;
  access: MyAccess | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  canViewTab: (tabId: string) => boolean;
  refreshAccess: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const PUBLIC_AUTH_PATHS = ['/login', '/setup', '/recuperar-password', '/dev/ciclos', '/alta', '/'];

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [access, setAccess] = useState<MyAccess | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const location = useLocation();
  const navigate = useNavigate();
  const sessionChecked = useRef(false);

  const refreshAccess = async () => {
    const data = await apiService.getMyAccess();
    setAccess(data);
  };

  useEffect(() => {
    consumeOAuthHashTokens();
    if (PUBLIC_AUTH_PATHS.includes(location.pathname)) {
      setIsLoading(false);
      return;
    }
    // Una sola vez por carga: revalidar en cada cambio de ruta dispara
    // /auth/me + /auth/refresh, y si fallan aborta el fetch del dashboard
    // (Chrome lo pinta como CORS + ERR_FAILED).
    if (sessionChecked.current) {
      return;
    }
    sessionChecked.current = true;
    (async () => {
      try {
        const u = await apiService.bootstrapSession();
        setUser(u);
        const a = await apiService.getMyAccess();
        setAccess(a);
      } catch {
        setUser(null);
        setAccess(null);
        if (location.pathname.startsWith('/app')) {
          navigate('/login', { replace: true });
        }
      } finally {
        setIsLoading(false);
      }
    })();
  }, [location.pathname, navigate]);

  const login = async (email: string, password: string) => {
    const u = await apiService.login(email, password);
    setUser(u);
    await refreshAccess();
  };

  const logout = async () => {
    await apiService.logout();
    setUser(null);
    setAccess(null);
    navigate('/login');
  };

  const canViewTab = (tabId: string) => {
    if (!access) return false;
    if (user?.is_superadmin) return true;
    // Defensivo a proposito: si el backend devuelve el permiso sin la lista
    // (usuario recien creado, respuesta parcial), esto se llama dentro del
    // render del menu y un undefined aqui tumba toda la aplicacion.
    return Array.isArray(access.tabs_permitidas) && access.tabs_permitidas.includes(tabId);
  };

  return (
    <AuthContext.Provider value={{ user, access, isLoading, login, logout, canViewTab, refreshAccess }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider');
  return ctx;
}
