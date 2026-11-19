/**
 * Chats de agentes · estilo editor.
 *
 * - Tira de pestañas arriba (persistida, reordenable, «+» para nuevo chat).
 * - Cada pestaña mantiene su conversación montada aunque esté oculta:
 *   cambiar de pestaña o de página no corta el stream.
 * - Inspector lateral (desktop) con los metadatos de la sesión activa;
 *   se muestra/oculta con el botón de la derecha y su estado se recuerda.
 * - Sin chat seleccionado: selector de agentes para abrir conversación.
 */
import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Alert,
  Box,
  CircularProgress,
  Divider,
  IconButton,
  Tooltip,
  Typography,
} from '@mui/material';
import ViewSidebarOutlinedIcon from '@mui/icons-material/ViewSidebarOutlined';
import { apiService } from '../services/api';
import { ChatSession, ConsultableAgent } from '../types/inbox';
import { useChatTabs, chatPath, lastChatId } from '../contexts/ChatTabsContext';
import { ChatTabStrip } from '../components/chats/ChatTabStrip';
import { ChatSessionHost } from '../components/chats/ChatSessionHost';
import { Sonny } from '../components/sonny/Sonny';
import { colors, fx, typeScale, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import axios from 'axios';

const INSPECTOR_KEY = 'cwp.chats.inspector';
const INSPECTOR_W = 288;

export function ChatsPage() {
  const { chatId } = useParams<{ chatId: string }>();
  const navigate = useNavigate();
  const { tabs, openTab, activeSessionId } = useChatTabs();
  const [agents, setAgents] = useState<ConsultableAgent[] | null>(null);
  const [agentsError, setAgentsError] = useState('');
  const [creating, setCreating] = useState(false);
  const [sessions, setSessions] = useState<Record<string, ChatSession>>({});
  const [mounted, setMounted] = useState<string[]>([]);
  const [inspectorOpen, setInspectorOpen] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(INSPECTOR_KEY) !== '0';
    } catch {
      return true;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(INSPECTOR_KEY, inspectorOpen ? '1' : '0');
    } catch {
      // sin almacenamiento
    }
  }, [inspectorOpen]);

  useEffect(() => {
    apiService
      .listConsultableAgents()
      .then(setAgents)
      .catch((err) => setAgentsError(errorMessage(err, 'No se pudieron cargar los agentes.')));
  }, []);

  // Sin :chatId pero con pestañas: vuelve al último chat abierto (o al más reciente).
  useEffect(() => {
    if (chatId || !tabs.length) return;
    const last = lastChatId();
    const target = tabs.find((t) => t.sessionId === last) ?? tabs[tabs.length - 1];
    navigate(chatPath(target.sessionId), { replace: true });
  }, [chatId, tabs, navigate]);

  // La URL manda: si hay :chatId garantizamos pestaña y la montamos una vez.
  useEffect(() => {
    if (!chatId) return;
    if (!tabs.some((t) => t.sessionId === chatId)) {
      openTab({ sessionId: chatId, agentSlug: '', agentName: 'Chat' });
      return;
    }
    setMounted((prev) => (prev.includes(chatId) ? prev : [...prev, chatId]));
  }, [chatId, tabs, openTab]);

  // Purgar montajes de pestañas cerradas.
  useEffect(() => {
    setMounted((prev) => {
      const next = prev.filter((id) => tabs.some((t) => t.sessionId === id));
      return next.length === prev.length ? prev : next;
    });
  }, [tabs]);

  const handleNewChat = useCallback(
    async (agent: ConsultableAgent) => {
      // Si ya hay una pestaña de ese agente, la activamos en vez de duplicar.
      const existing = tabs.find((t) => t.agentSlug === agent.slug);
      if (existing) {
        navigate(chatPath(existing.sessionId));
        return;
      }
      setCreating(true);
      try {
        const s = await apiService.createChatSession(agent.slug);
        openTab({
          sessionId: s.id,
          agentSlug: s.agent_slug,
          agentName: s.agent_name || agent.name,
          agentSonny: s.agent_sonny,
        });
      } catch (err) {
        setAgentsError(
          axios.isAxiosError(err) && err.response?.status === 401
            ? 'Tu sesión ha expirado. Cierra sesión e inicia sesión de nuevo.'
            : errorMessage(err, 'No se pudo abrir el chat.'),
        );
      } finally {
        setCreating(false);
      }
    },
    [tabs, navigate, openTab],
  );

  const onSessionLoaded = useCallback((s: ChatSession) => {
    setSessions((prev) => ({ ...prev, [s.id]: s }));
  }, []);

  const activeSession = activeSessionId ? sessions[activeSessionId] ?? null : null;
  const panes = tabs.filter((t) => mounted.includes(t.sessionId));
  const showEmpty = !chatId;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, height: '100%' }}>
      <ChatTabStrip
        agents={agents}
        creating={creating}
        onNewChat={(a) => void handleNewChat(a)}
        trailing={
          <Tooltip title={inspectorOpen ? 'Ocultar inspector' : 'Mostrar inspector'}>
            <IconButton
              size="small"
              onClick={() => setInspectorOpen((v) => !v)}
              aria-label="Mostrar u ocultar el inspector de sesión"
              aria-expanded={inspectorOpen}
              sx={{ display: { xs: 'none', lg: 'inline-flex' }, color: inspectorOpen ? colors.text.primary : colors.text.disabled }}
            >
              <ViewSidebarOutlinedIcon fontSize="small" sx={{ transform: 'scaleX(-1)' }} />
            </IconButton>
          </Tooltip>
        }
      />

      {agentsError && (
        <Alert severity="error" onClose={() => setAgentsError('')} sx={{ m: 1.5 }}>
          {agentsError}
        </Alert>
      )}

      <Box sx={{ flex: 1, minHeight: 0, display: 'flex' }}>
        {/* Conversaciones: montadas una vez, ocultas con display:none. */}
        <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', position: 'relative' }}>
          {panes.map((t) => (
            <Box
              key={t.sessionId}
              role="tabpanel"
              sx={{
                display: t.sessionId === activeSessionId ? 'flex' : 'none',
                flexDirection: 'column',
                flex: 1,
                minHeight: 0,
                position: 'absolute',
                inset: 0,
              }}
            >
              <ChatSessionHost
                sessionId={t.sessionId}
                agents={agents}
                onSessionLoaded={onSessionLoaded}
                active={t.sessionId === activeSessionId}
              />
            </Box>
          ))}

          {showEmpty && (
            <EmptyChats
              agents={agents}
              creating={creating}
              onPick={(a) => void handleNewChat(a)}
              hasTabs={tabs.length > 0}
            />
          )}
        </Box>

        {/* Inspector lateral: metadatos de la sesión activa (desktop).
            El ancho anima de 288 → 0 para que el chat respire al ocultarlo. */}
        <Box
          sx={{
            width: { xs: 0, lg: inspectorOpen && chatId ? INSPECTOR_W : 0 },
            flexShrink: 0,
            overflow: 'hidden',
            transition: `width ${fx.duration.slow}ms ${fx.ease}`,
            display: { xs: 'none', lg: 'block' },
          }}
        >
          <Box
            component="aside"
            aria-label="Inspector de sesión"
            aria-hidden={!inspectorOpen}
            sx={{
              width: INSPECTOR_W,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              borderLeft: `1px solid ${colors.border.subtle}`,
              bgcolor: colors.background.paper,
              overflowY: 'auto',
              opacity: inspectorOpen && chatId ? 1 : 0,
              transition: `opacity ${fx.duration.base}ms ease-out`,
            }}
          >
            <SessionInspector session={activeSession} />
          </Box>
        </Box>
      </Box>
    </Box>
  );
}

/* ── Estado vacío: selector de agente ── */

function EmptyChats({
  agents,
  creating,
  onPick,
  hasTabs,
}: {
  agents: ConsultableAgent[] | null;
  creating: boolean;
  onPick: (a: ConsultableAgent) => void;
  hasTabs: boolean;
}) {
  return (
    <Box
      className="cwp-page-enter"
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 3,
        p: 3,
        minHeight: 0,
        overflow: 'auto',
      }}
    >
      <Box sx={{ textAlign: 'center' }}>
        <Typography
          sx={{
            fontFamily: typography.fontFamilyMono,
            fontSize: typeScale.micro,
            letterSpacing: '0.14em',
            textTransform: 'uppercase',
            color: colors.text.disabled,
            mb: 1,
          }}
        >
          {hasTabs ? 'Selecciona una pestaña o abre otra conversación' : 'Consola de agentes'}
        </Typography>
        <Typography sx={{ fontSize: typeScale.title, fontWeight: 500, color: colors.text.primary }}>
          ¿Con quién quieres hablar?
        </Typography>
      </Box>

      {agents === null ? (
        <CircularProgress size={22} />
      ) : agents.length === 0 ? (
        <Typography sx={{ color: colors.text.secondary, fontSize: typeScale.body }}>
          No tienes agentes consultables todavía.
        </Typography>
      ) : (
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 200px), 1fr))',
            gap: 1,
            width: '100%',
            maxWidth: 720,
          }}
        >
          {agents.map((a, i) => (
            <Box
              key={a.slug}
              component="button"
              type="button"
              disabled={creating}
              onClick={() => onPick(a)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 1.25,
                px: 1.5,
                py: 1.5,
                border: `1px solid ${colors.border.subtle}`,
                borderRadius: '10px',
                bgcolor: colors.background.paper,
                color: colors.text.primary,
                cursor: 'pointer',
                textAlign: 'left',
                font: 'inherit',
                animation: `cwp-fade-up 320ms ${fx.ease} ${i * 40}ms both`,
                transition: `border-color ${fx.duration.fast}ms ease-out, background-color ${fx.duration.fast}ms ease-out`,
                '&:hover': { borderColor: colors.border.strong, bgcolor: colors.background.secondary },
                '&:disabled': { opacity: 0.6, cursor: 'default' },
              }}
            >
              <Sonny seed={a.slug} size={30} still title={null} />
              <Box sx={{ minWidth: 0 }}>
                <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
                  {a.name}
                </Typography>
                <Typography noWrap sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: colors.text.disabled }}>
                  {a.slug}
                </Typography>
              </Box>
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}

/* ── Inspector ── */

function InspectorRow({ label, value, mono }: { label: string; value: React.ReactNode; mono?: boolean }) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.25 }}>
      <Typography
        sx={{
          fontFamily: typography.fontFamilyMono,
          fontSize: '10px',
          letterSpacing: '0.12em',
          textTransform: 'uppercase',
          color: colors.text.disabled,
        }}
      >
        {label}
      </Typography>
      <Typography
        sx={{
          fontSize: typeScale.caption,
          color: colors.text.primary,
          ...(mono ? { fontFamily: typography.fontFamilyMono, wordBreak: 'break-all' } : {}),
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

const STATUS_LABEL: Record<string, string> = {
  complete: 'Completado',
  running: 'En conversación',
};

function SessionInspector({ session }: { session: ChatSession | null }) {
  if (!session) {
    return (
      <Box sx={{ p: 2.5 }}>
        <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary }}>
          Cargando sesión…
        </Typography>
      </Box>
    );
  }
  const lastMsg = session.messages[session.messages.length - 1];
  return (
    <Box sx={{ p: 2.5, display: 'flex', flexDirection: 'column', gap: 2.5 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
        <Sonny seed={session.agent_sonny || session.agent_slug} size={36} still title={null} />
        <Box sx={{ minWidth: 0 }}>
          <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
            {session.agent_name}
          </Typography>
          <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: colors.text.disabled }}>
            {STATUS_LABEL[session.status] ?? 'Nuevo chat'}
          </Typography>
        </Box>
      </Box>

      <Divider sx={{ borderColor: colors.border.subtle }} />

      <InspectorRow label="Sesión" value={session.id} mono />
      <InspectorRow label="Correlación" value={session.correlation_id} mono />
      <InspectorRow label="Agente" value={session.agent_slug} mono />
      <InspectorRow label="Contexto" value={session.asset_ctx || 'Sin contexto de sesión'} />
      <InspectorRow label="Mensajes" value={String(session.messages.length)} />
      {lastMsg && (
        <InspectorRow
          label="Última actividad"
          value={new Date(lastMsg.created_at).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' })}
        />
      )}

      {session.files && session.files.length > 0 && (
        <>
          <Divider sx={{ borderColor: colors.border.subtle }} />
          <InspectorRow label="Ficheros" value={`${session.files.length} adjunto${session.files.length > 1 ? 's' : ''}`} />
        </>
      )}
    </Box>
  );
}

