/**
 * Pestañas de chats de agentes (estilo editor).
 *
 * Estado global de sesiones abiertas: cada pestaña mantiene su ChatPanel
 * montado aunque esté oculto, así los streams SSE no se cortan al cambiar
 * de pestaña o de página. Se persiste en localStorage para sobrevivir a
 * recargas (p. ej. el cambio de tema claro/oscuro).
 */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

export interface ChatTab {
  sessionId: string;
  agentSlug: string;
  agentName: string;
  agentSonny?: string | null;
  openedAt: number;
}

interface ChatTabsContextValue {
  tabs: ChatTab[];
  /** Abre (o activa) una pestaña y navega a ella. */
  openTab: (tab: { sessionId: string; agentSlug: string; agentName: string; agentSonny?: string | null }) => void;
  /** Navega a una pestaña existente sin alterar la lista. */
  activateTab: (sessionId: string) => void;
  closeTab: (sessionId: string) => void;
  /** Rellena título/icono cuando la sesión termina de cargar. */
  updateTab: (sessionId: string, patch: Partial<Omit<ChatTab, 'sessionId' | 'openedAt'>>) => void;
  moveTab: (sessionId: string, beforeSessionId: string | null) => void;
  /** sessionId activo según la URL (null si no estamos en /app/chats/:id). */
  activeSessionId: string | null;
  isChatRoute: boolean;
}

const ChatTabsContext = createContext<ChatTabsContextValue | null>(null);

const LS_KEY = 'cwp.chat.tabs.v1';
const LS_LAST = 'cwp.chat.last';
const MAX_TABS = 12;

/** Último chat abierto; al volver a /app/chats se restaura este en vez del selector. */
export function lastChatId(): string | null {
  try {
    return window.localStorage.getItem(LS_LAST);
  } catch {
    return null;
  }
}

function loadTabs(): ChatTab[] {
  try {
    const raw = window.localStorage.getItem(LS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as ChatTab[];
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((t) => t && typeof t.sessionId === 'string' && typeof t.agentSlug === 'string');
  } catch {
    return [];
  }
}

function persistTabs(tabs: ChatTab[]) {
  try {
    window.localStorage.setItem(LS_KEY, JSON.stringify(tabs));
  } catch {
    // sin almacenamiento
  }
}

export function chatPath(sessionId: string) {
  return `/app/chats/${sessionId}`;
}

export function ChatTabsProvider({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [tabs, setTabs] = useState<ChatTab[]>(loadTabs);
  const tabsRef = useRef(tabs);
  tabsRef.current = tabs;

  const commit = useCallback((next: ChatTab[]) => {
    tabsRef.current = next;
    setTabs(next);
    persistTabs(next);
  }, []);

  const activeSessionId = useMemo(() => {
    const m = location.pathname.match(/^\/app\/(?:chats|inbox\/chats)\/([^/]+)/);
    return m ? m[1] : null;
  }, [location.pathname]);

  const isChatRoute = location.pathname.startsWith('/app/chats') || location.pathname.startsWith('/app/inbox/chats');

  // Recuerda la última pestaña vista para restaurarla al volver a /app/chats.
  useEffect(() => {
    if (!activeSessionId) return;
    try {
      window.localStorage.setItem(LS_LAST, activeSessionId);
    } catch {
      // sin almacenamiento
    }
  }, [activeSessionId]);

  const openTab = useCallback(
    (tab: { sessionId: string; agentSlug: string; agentName: string; agentSonny?: string | null }) => {
      const current = tabsRef.current;
      if (!current.some((t) => t.sessionId === tab.sessionId)) {
        let next = [...current, { ...tab, openedAt: Date.now() }];
        // Cap: se descarta la pestaña más antigua que no esté activa.
        while (next.length > MAX_TABS) {
          const idx = next.findIndex((t) => t.sessionId !== activeSessionId);
          if (idx === -1) break;
          next = next.filter((_, i) => i !== idx);
        }
        commit(next);
      }
      navigate(chatPath(tab.sessionId));
    },
    [activeSessionId, commit, navigate],
  );

  const activateTab = useCallback(
    (sessionId: string) => {
      if (tabsRef.current.some((t) => t.sessionId === sessionId)) {
        navigate(chatPath(sessionId));
      }
    },
    [navigate],
  );

  const closeTab = useCallback(
    (sessionId: string) => {
      const current = tabsRef.current;
      const idx = current.findIndex((t) => t.sessionId === sessionId);
      if (idx === -1) return;
      const next = current.filter((t) => t.sessionId !== sessionId);
      commit(next);
      if (activeSessionId === sessionId) {
        const neighbor = next[idx - 1] ?? next[idx] ?? next[next.length - 1];
        navigate(neighbor ? chatPath(neighbor.sessionId) : '/app/chats', { replace: true });
      }
    },
    [activeSessionId, commit, navigate],
  );

  const updateTab = useCallback(
    (sessionId: string, patch: Partial<Omit<ChatTab, 'sessionId' | 'openedAt'>>) => {
      const current = tabsRef.current;
      const idx = current.findIndex((t) => t.sessionId === sessionId);
      if (idx === -1) return;
      const merged = { ...current[idx], ...patch };
      if (merged.agentName === current[idx].agentName && merged.agentSonny === current[idx].agentSonny) return;
      commit(current.map((t, i) => (i === idx ? merged : t)));
    },
    [commit],
  );

  const moveTab = useCallback(
    (sessionId: string, beforeSessionId: string | null) => {
      const current = tabsRef.current;
      const from = current.findIndex((t) => t.sessionId === sessionId);
      if (from === -1) return;
      const item = current[from];
      let next = current.filter((t) => t.sessionId !== sessionId);
      const to = beforeSessionId === null ? next.length : next.findIndex((t) => t.sessionId === beforeSessionId);
      next.splice(to === -1 ? next.length : to, 0, item);
      commit(next);
    },
    [commit],
  );

  const value = useMemo(
    () => ({ tabs, openTab, activateTab, closeTab, updateTab, moveTab, activeSessionId, isChatRoute }),
    [tabs, openTab, activateTab, closeTab, updateTab, moveTab, activeSessionId, isChatRoute],
  );

  return <ChatTabsContext.Provider value={value}>{children}</ChatTabsContext.Provider>;
}

export function useChatTabs(): ChatTabsContextValue {
  const ctx = useContext(ChatTabsContext);
  if (!ctx) {
    // Fuera del provider (tests, páginas públicas): no-op seguro.
    return {
      tabs: [],
      openTab: () => undefined,
      activateTab: () => undefined,
      closeTab: () => undefined,
      updateTab: () => undefined,
      moveTab: () => undefined,
      activeSessionId: null,
      isChatRoute: false,
    };
  }
  return ctx;
}
