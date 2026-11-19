/**
 * Aloja un ChatPanel por pestaña: carga la sesión una vez, la mantiene
 * montada aunque la pestaña esté oculta (el stream no se corta) y
 * propaga metadatos a la tira de pestañas y al inspector.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Box, CircularProgress, IconButton, Tooltip } from '@mui/material';
import DashboardCustomizeOutlinedIcon from '@mui/icons-material/DashboardCustomizeOutlined';
import { apiService } from '../../services/api';
import { ChatSession, ChatStreamEvent, ConsultableAgent } from '../../types/inbox';
import { OpenApp } from '../../types/workspace';
import { AgentWorkspace } from '../workspace/AgentWorkspace';
import { errorMessage } from '../../utils/errorMessage';
import { useChatTabs } from '../../contexts/ChatTabsContext';
import { ChatPanel } from '../ChatPanel';

export function ChatSessionHost({
  sessionId,
  agents,
  onSessionLoaded,
  active = true,
}: {
  sessionId: string;
  agents: ConsultableAgent[] | null;
  onSessionLoaded?: (session: ChatSession) => void;
  /** true cuando su pestaña es la visible: el cuadro de texto recibe el foco. */
  active?: boolean;
}) {
  const { updateTab } = useChatTabs();
  const [session, setSession] = useState<ChatSession | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [resetting, setResetting] = useState(false);
  const loadedRef = useRef<string | null>(null);
  // CWP10 · lienzo del agente: pantallas MCP Apps y artefactos junto a la conversación.
  const [workspaceOpen, setWorkspaceOpen] = useState(true);
  const [openApps, setOpenApps] = useState<OpenApp[]>([]);
  const [activeKey, setActiveKey] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  const sendRef = useRef<((text: string) => void) | null>(null);
  const seenAppMessages = useRef(new Set<string>());
  const [focusArtifactId, setFocusArtifactId] = useState<string | null>(null);
  // Lienzo movible: anclado izquierda/derecha y ancho arrastrable (persistido).
  const [dock, setDock] = useState<'left' | 'right'>(() => (localStorage.getItem('cwp_ws_dock') as 'left' | 'right') || 'right');
  const [wsWidth, setWsWidth] = useState<number>(() => Number(localStorage.getItem('cwp_ws_width')) || 0);
  const containerRef = useRef<HTMLDivElement>(null);

  const toggleDock = useCallback(() => {
    setDock((d) => {
      const next = d === 'right' ? 'left' : 'right';
      localStorage.setItem('cwp_ws_dock', next);
      return next;
    });
  }, []);

  const startResize = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    const fromRight = localStorage.getItem('cwp_ws_dock') !== 'left';
    const move = (ev: MouseEvent) => {
      const px = fromRight ? rect.right - ev.clientX : ev.clientX - rect.left;
      const w = Math.max(320, Math.min(px, rect.width * 0.75));
      setWsWidth(w);
      localStorage.setItem('cwp_ws_width', String(Math.round(w)));
    };
    const up = () => {
      document.removeEventListener('mousemove', move);
      document.removeEventListener('mouseup', up);
    };
    document.addEventListener('mousemove', move);
    document.addEventListener('mouseup', up);
  }, []);


  const editFile = useCallback(
    async (fileId: string) => {
      if (!session) return;
      const a = await apiService.createOfficeArtifact(session.id, { file_id: fileId });
      setWorkspaceOpen(true);
      setRefreshKey((k) => k + 1);
      setFocusArtifactId(a.id);
    },
    [session],
  );

  const openApp = useCallback((app: OpenApp) => {
    setOpenApps((prev) => (prev.some((a) => a.key === app.key) ? prev : [...prev, app]));
    setActiveKey(app.key);
    setWorkspaceOpen(true);
  }, []);

  // Apps del departamento: /app/chats/:id?app=<id> abre la pantalla guardada en el lienzo.
  useEffect(() => {
    const appId = new URLSearchParams(window.location.search).get('app');
    if (!appId || !session) return;
    apiService
      .getDepartmentApp(appId)
      .then((a) => {
        if (!a) return;
        if (a.kind === 'a2ui' && a.spec.surface) {
          openApp({ key: `app:${a.id}`, kind: 'a2ui', tool: 'a2ui', title: a.name, tool_input: {}, surface: a.spec.surface });
        } else if (a.kind === 'html' && a.spec.html) {
          openApp({ key: `app:${a.id}`, kind: 'html', tool: 'html', title: a.name, tool_input: {}, html: a.spec.html });
        } else if (a.spec.tool) {
          openApp({ key: `app:${a.id}`, kind: 'mcp_app', tool: a.spec.tool, server: a.spec.server, title: a.name, tool_input: a.spec.tool_input ?? {}, tool_result: null });
        }
      })
      .catch(() => undefined);
  }, [session?.id, openApp]);

  const onStreamEvent = useCallback((event: ChatStreamEvent) => {
    if (event.type === 'action_pending') {
      setWorkspaceOpen(true);
      setRefreshKey((k) => k + 1);
    } else if (event.type === 'tool_done' && String(event.tool).startsWith('artefacto_')) {
      setWorkspaceOpen(true);
      setRefreshKey((k) => k + 1);
    }
  }, []);

  // Al llegar la respuesta, abre en el lienzo las pantallas que trae (bloques mcp_app).
  const handleSessionUpdate = useCallback(
    (s: ChatSession) => {
      setSession(s);
      onSessionLoaded?.(s);
      setRefreshKey((k) => k + 1);
      const last = [...s.messages].reverse().find((m) => m.role === 'agent');
      if (!last || seenAppMessages.current.has(last.id)) return;
      seenAppMessages.current.add(last.id);
      (last.content_blocks ?? []).forEach((b, idx) => {
        if (b.type === 'a2ui' && b.surface) {
          openApp({ key: `a2ui:${b.surface.surfaceId}`, kind: 'a2ui', tool: 'a2ui', title: b.title || 'Pantalla', tool_input: {}, surface: b.surface });
        } else if (b.type === 'mcp_app' && b.tool) {
          openApp({
            key: `${b.tool}:${idx}:${JSON.stringify(b.tool_input ?? {})}`,
            tool: b.tool,
            server: b.server,
            title: b.title || b.tool,
            tool_input: b.tool_input ?? {},
            tool_result: b.tool_result ?? null,
          });
        }
      });
    },
    [onSessionLoaded, openApp],
  );

  useEffect(() => {
    if (loadedRef.current === sessionId) return;
    loadedRef.current = sessionId;
    // Con StrictMode el efecto se monta dos veces: se descarta la respuesta solo si cambió la sesión.
    const stale = () => loadedRef.current !== sessionId;
    setLoading(true);
    setError('');
    apiService
      .getChatSession(sessionId)
      .then((s) => {
        if (stale()) return;
        s.messages.forEach((m) => seenAppMessages.current.add(m.id));
        setSession(s);
        updateTab(s.id, {
          agentSlug: s.agent_slug,
          agentName: s.agent_name,
          agentSonny: s.agent_sonny,
        });
        onSessionLoaded?.(s);
      })
      .catch((err) => {
        if (!stale()) setError(errorMessage(err, 'No se pudo abrir la conversación.'));
      })
      .finally(() => {
        if (!stale()) setLoading(false);
      });
  }, [sessionId, updateTab, onSessionLoaded]);

  const suggestions = agents?.find((a) => a.slug === session?.agent_slug)?.suggestions ?? [];

  const handleReset = async () => {
    if (!session?.agent_slug) return;
    setResetting(true);
    try {
      const next = await apiService.createChatSession(session.agent_slug);
      setOpenApps([]);
      setSession(next);
      updateTab(next.id, { agentSlug: next.agent_slug, agentName: next.agent_name, agentSonny: next.agent_sonny });
      onSessionLoaded?.(next);
    } catch {
      setError('No se pudo iniciar una nueva conversación.');
    } finally {
      setResetting(false);
    }
  };

  if (loading && !session) {
    return (
      <Box sx={{ flex: 1, display: 'grid', placeItems: 'center', minHeight: 0 }}>
        <CircularProgress size={22} />
      </Box>
    );
  }
  if (error && !session) {
    return (
      <Alert severity="error" sx={{ m: 2 }}>
        {error}
      </Alert>
    );
  }
  if (!session) return null;

  const divider = (
    <Box
      role="separator"
      aria-orientation="vertical"
      onMouseDown={startResize}
      sx={{ width: 6, flexShrink: 0, cursor: 'col-resize', '&:hover': { bgcolor: 'action.hover' }, display: { xs: 'none', md: 'block' } }}
    />
  );

  const workspacePane = workspaceOpen ? (
    <Box
      sx={{
        width: { xs: '100%', md: wsWidth ? `${wsWidth}px` : '48%' },
        minWidth: { md: 320 },
        maxWidth: { md: '75%' },
        flexShrink: 0,
        display: 'flex',
        flexDirection: 'column',
        minHeight: 0,
      }}
    >
      <AgentWorkspace
        sessionId={session.id}
        openApps={openApps}
        activeKey={activeKey}
        onActivate={setActiveKey}
        onOpenApp={openApp}
        onCloseApp={(key) => setOpenApps((prev) => prev.filter((a) => a.key !== key))}
        onClose={() => setWorkspaceOpen(false)}
        refreshKey={refreshKey}
        onSendMessage={(text) => sendRef.current?.(text)}
        focusArtifactId={focusArtifactId}
        dock={dock}
        onToggleDock={toggleDock}
      />
    </Box>
  ) : null;

  return (
    <Box ref={containerRef} sx={{ flex: 1, minHeight: 0, display: 'flex' }}>
      {dock === 'left' && workspacePane}
      {dock === 'left' && workspaceOpen && divider}
      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', position: 'relative' }}>
        <ChatPanel
          session={session}
          suggestions={suggestions}
          onSessionUpdate={handleSessionUpdate}
          onResetSession={handleReset}
          resetting={resetting}
          variant="page"
          autoFocus={active}
          onStreamEvent={onStreamEvent}
          onOpenApp={openApp}
          onEditFile={(fileId) => void editFile(fileId).catch(() => setError('No se pudo abrir el fichero en el lienzo.'))}
          sendRef={sendRef}
        />
        {!workspaceOpen && (
          <Tooltip title="Abrir lienzo (artefactos y pantallas)">
            <IconButton
              size="small"
              onClick={() => setWorkspaceOpen(true)}
              aria-label="Abrir lienzo del agente"
              sx={{ position: 'absolute', top: 8, right: 8 }}
            >
              <DashboardCustomizeOutlinedIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
      </Box>
      {dock === 'right' && workspaceOpen && divider}
      {dock === 'right' && workspacePane}
    </Box>
  );
}
