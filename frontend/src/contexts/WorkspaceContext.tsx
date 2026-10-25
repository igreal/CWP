/**
 * CWP 5.0 · dónde estamos: empresa (logo y color de marca) y departamento (color y rótulo).
 * Solo el superadmin cambia de empresa o de departamento; al cambiar se recarga la consola
 * para que todas las vistas lean ya en el nuevo contexto.
 */
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { useAuth } from './AuthContext';
import { WorkspaceContextInfo, workspaceApi } from '../services/workspaceApi';

interface WorkspaceCtx {
  info: WorkspaceContextInfo | null;
  loading: boolean;
  reload: () => Promise<void>;
  switchTo: (tenant: string | undefined, department: string | undefined) => Promise<void>;
  isCompanyAdmin: boolean;
}

const Ctx = createContext<WorkspaceCtx | undefined>(undefined);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [info, setInfo] = useState<WorkspaceContextInfo | null>(null);
  const [loading, setLoading] = useState(false);

  const reload = useCallback(async () => {
    if (!user) {
      setInfo(null);
      return;
    }
    setLoading(true);
    try {
      setInfo(await workspaceApi.context());
    } catch {
      setInfo(null);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void reload();
  }, [reload]);

  // Marca de la empresa: el color corporativo es el acento global (--cwp-accent).
  const brandColor = info?.tenant?.brand_color;
  useEffect(() => {
    const root = document.documentElement;
    if (brandColor) root.style.setProperty('--cwp-accent', brandColor);
    else root.style.removeProperty('--cwp-accent');
  }, [brandColor]);

  const switchTo = useCallback(async (tenant: string | undefined, department: string | undefined) => {
    await workspaceApi.switchContext(tenant, department);
    // Todas las vistas (agentes, inbox, conocimiento…) deben releerse en el nuevo contexto
    window.location.assign('/app');
  }, []);

  const isCompanyAdmin = Boolean(info && (info.is_superadmin || info.level === 'company_admin'));

  return <Ctx.Provider value={{ info, loading, reload, switchTo, isCompanyAdmin }}>{children}</Ctx.Provider>;
}

export function useWorkspace(): WorkspaceCtx {
  const v = useContext(Ctx);
  if (!v) throw new Error('useWorkspace fuera de WorkspaceProvider');
  return v;
}
