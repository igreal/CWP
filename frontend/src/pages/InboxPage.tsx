/**
 * CWP 3.2 · Mi inbox
 *
 * Dos partes:
 * - **Agentes**: panel de lo que está corriendo ahora (ciclos, encargos, mensajes) y del equipo de
 *   agentes disponible, con su estado y los atajos para consultar o lanzar un ciclo.
 * - **Bandeja**: los mensajes que los agentes le dejan a la persona (avisos, problemas, dudas, fallos,
 *   trabajo terminado, acciones pendientes). Las dudas se responden desde aquí y la respuesta vuelve
 *   al agente por el bus. La pestaña «Historial» conserva la actividad trazada de antes.
 */
import axios from 'axios';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Collapse,
  IconButton,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from '@mui/material';
import { Sonny, sonnyForAgentState } from '../components/sonny/Sonny';
import ChatOutlinedIcon from '@mui/icons-material/ChatOutlined';
import EuroIcon from '@mui/icons-material/Euro';
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutline';
import ArchiveOutlinedIcon from '@mui/icons-material/ArchiveOutlined';
import UnarchiveOutlinedIcon from '@mui/icons-material/UnarchiveOutlined';
import MarkEmailUnreadOutlinedIcon from '@mui/icons-material/MarkEmailUnreadOutlined';
import DoneAllIcon from '@mui/icons-material/DoneAll';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined';
import { useNavigate } from 'react-router-dom';
import { AgentChatDrawer } from '../components/AgentChatDrawer';
import { RunDrawer } from '../components/RunDrawer';
import { LaunchRunDialog } from '../components/LaunchRunDialog';
import { CorporateButton, EmptyState, KpiCompactStrip, PageShell, RefreshButton } from '../components/ui';
import { CorporateTitle } from '../components/ui/CorporateTitle';
import { apiService } from '../services/api';
import {
  AgentJob,
  AgentPanel,
  AgentPanelItem,
  AgentPanelState,
  bandejaApi,
  Notice,
  NoticeCounts,
  NoticeFilter,
  noticeHref,
  sinceLabel,
} from '../services/busApi';
import { ChatSession, ConsultableAgent, InboxItem } from '../types/inbox';
import { colors, typeScale, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';

const POLL_MS = 10_000;

/** Amarillo de «sin saldo» (igual en los dos temas, con el símbolo €). */
const SIN_SALDO_COLOR = '#E8B400';

const STATE_META: Record<AgentPanelState, { label: string; color: string }> = {
  sin_saldo: { label: 'Sin saldo de IA', color: SIN_SALDO_COLOR },
  bloqueado: { label: 'Bloqueado', color: colors.error.main },
  esperando_persona: { label: 'En espera', color: colors.warning.main },
  terminado: { label: 'Tarea terminada', color: colors.success.main },
  trabajando: { label: 'Trabajando', color: colors.success.main },
  en_cola: { label: 'Con trabajo en cola', color: colors.info.main },
  disponible: { label: 'Disponible', color: colors.border.strong },
  pausado: { label: 'Pausado', color: colors.border.subtle },
};

const KIND_LABEL: Record<string, string> = {
  aviso: 'Aviso',
  problema: 'Problema',
  duda: 'Duda',
  fallo: 'Fallo',
  terminado: 'Terminado',
  accion: 'Acción',
  respuesta: 'Respuesta',
};

const KIND_COLOR: Record<string, 'default' | 'success' | 'error' | 'info' | 'warning'> = {
  aviso: 'default',
  problema: 'warning',
  duda: 'info',
  fallo: 'error',
  terminado: 'success',
  accion: 'warning',
  respuesta: 'info',
};

type Tab = NoticeFilter | 'historial';

const TABS: { key: Tab; label: string; count?: keyof NoticeCounts }[] = [
  { key: 'todo', label: 'Todo', count: 'total' },
  { key: 'sin_leer', label: 'Sin leer', count: 'sin_leer' },
  { key: 'accion', label: 'Acción', count: 'accion' },
  { key: 'dudas', label: 'Dudas', count: 'dudas' },
  { key: 'problemas', label: 'Problemas', count: 'problemas' },
  { key: 'terminados', label: 'Terminados', count: 'terminados' },
  { key: 'archivados', label: 'Archivo' },
  { key: 'historial', label: 'Historial' },
];

const MonoLabel = ({ children }: { children: React.ReactNode }) => (
  <Typography
    component="span"
    sx={{
      fontFamily: typography.fontFamilyMono,
      fontSize: '10.5px',
      letterSpacing: '0.06em',
      textTransform: 'uppercase',
      color: 'text.secondary',
      fontWeight: 600,
    }}
  >
    {children}
  </Typography>
);

const Panel = ({ title, action, children }: { title: React.ReactNode; action?: React.ReactNode; children: React.ReactNode }) => (
  <Box
    sx={{
      border: `1px solid ${colors.border.subtle}`,
      borderRadius: '12px',
      bgcolor: 'background.paper',
      overflow: 'hidden',
      display: 'flex',
      flexDirection: 'column',
      minHeight: 0,
    }}
  >
    <Box
      sx={{
        px: 2,
        py: 1.25,
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        borderBottom: `1px solid ${colors.border.subtle}`,
        minHeight: 48,
      }}
    >
      <MonoLabel>{title}</MonoLabel>
      <Box sx={{ ml: 'auto', display: 'flex', gap: 1, alignItems: 'center' }}>{action}</Box>
    </Box>
    {children}
  </Box>
);

export function InboxPage() {
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [panel, setPanel] = useState<AgentPanel | null>(null);
  const [agents, setAgents] = useState<ConsultableAgent[]>([]);
  const [tab, setTab] = useState<Tab>('todo');
  const [notices, setNotices] = useState<Notice[] | null>(null);
  const [counts, setCounts] = useState<NoticeCounts | null>(null);
  const [history, setHistory] = useState<InboxItem[] | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  const [chatOpen, setChatOpen] = useState(false);
  const [session, setSession] = useState<ChatSession | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [openingAgentSlug, setOpeningAgentSlug] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [launchAgent, setLaunchAgent] = useState<ConsultableAgent | null>(null);
  const [runDrawerOpen, setRunDrawerOpen] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);

  const loadPanel = useCallback(async () => {
    try {
      const [p, a] = await Promise.all([bandejaApi.panel(), apiService.listConsultableAgents()]);
      setPanel(p);
      setAgents(a);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cargar el panel de agentes.'));
    }
  }, []);

  const loadTray = useCallback(async () => {
    try {
      if (tab === 'historial') {
        const summary = await apiService.getInboxSummary();
        setHistory(summary.items);
        setCounts(await bandejaApi.counts());
      } else {
        const r = await bandejaApi.list(tab);
        setNotices(r.avisos);
        setCounts(r.contadores);
      }
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cargar la bandeja.'));
    }
  }, [tab]);

  const reload = useCallback(() => {
    void loadPanel();
    void loadTray();
  }, [loadPanel, loadTray]);

  useEffect(() => {
    setNotices(null);
    void loadTray();
  }, [loadTray]);

  useEffect(() => {
    void loadPanel();
    const id = window.setInterval(() => {
      void loadPanel();
      void loadTray();
    }, POLL_MS);
    return () => window.clearInterval(id);
  }, [loadPanel, loadTray]);

  // ─── acciones de agentes (chat, ciclos) ───
  const openChat = async (agentSlug: string, inboxItemSlug?: string) => {
    setOpeningAgentSlug(agentSlug);
    setError('');
    try {
      const agent = agents.find((a) => a.slug === agentSlug);
      if (!inboxItemSlug && session?.agent_slug === agentSlug) {
        setSuggestions(agent?.suggestions ?? []);
        setChatOpen(true);
        return;
      }
      const s = await apiService.createChatSession(agentSlug, inboxItemSlug);
      setSession(s);
      setSuggestions(agent?.suggestions ?? []);
      setChatOpen(true);
    } catch (err) {
      setError(
        axios.isAxiosError(err) && err.response?.status === 401
          ? 'Tu sesión ha expirado. Cierra sesión e inicia sesión de nuevo.'
          : errorMessage(err, 'No se pudo abrir el chat.'),
      );
    } finally {
      setOpeningAgentSlug(null);
    }
  };

  const handleResetChat = async () => {
    if (!session?.agent_slug) return;
    setResetting(true);
    try {
      const agent = agents.find((a) => a.slug === session.agent_slug);
      setSession(await apiService.createChatSession(session.agent_slug));
      setSuggestions(agent?.suggestions ?? []);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo iniciar una nueva conversación.'));
    } finally {
      setResetting(false);
    }
  };

  const openRun = (runId: string) => {
    setActiveRunId(runId);
    setRunDrawerOpen(true);
  };

  const openJob = (j: AgentJob) => {
    if (j.tipo === 'ciclo') openRun(j.id);
    else if (j.tipo === 'expediente') navigate(`/app/expedientes/${j.id}`);
    else navigate(`/app/mensajeria?m=${j.id}`);
  };

  const openNoticeTarget = (n: Notice) => {
    if (n.enlace?.tipo === 'ciclo') {
      openRun(n.enlace.id);
      return;
    }
    const href = noticeHref(n.enlace);
    if (href) navigate(href);
  };

  // ─── bandeja ───
  const patchNotice = async (n: Notice, p: { leido?: boolean; archivado?: boolean }) => {
    try {
      const upd = await bandejaApi.mark(n.id, p);
      setNotices((prev) =>
        (prev || [])
          .map((x) => (x.id === n.id ? { ...x, ...upd } : x))
          .filter((x) => (tab === 'archivados' ? x.archivado : !x.archivado)),
      );
      setCounts(await bandejaApi.counts());
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const toggleOpen = (n: Notice) => {
    const next = openId === n.id ? null : n.id;
    setOpenId(next);
    if (next && !n.leido) void patchNotice(n, { leido: true });
  };

  const totals = panel?.totales;
  const consultable = useMemo(() => new Map(agents.map((a) => [a.slug, a])), [agents]);

  return (
    <PageShell fullHeight>
      {/* Cabecera compacta */}
      <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1.5, mb: 1.25, flexShrink: 0 }}>
        <CorporateTitle
          level="h2"
          variant="editorialSubtle"
          sx={{ pb: 0.5, borderBottom: `2px solid ${colors.primary.main}` }}
        >
          Mi inbox
        </CorporateTitle>
        <KpiCompactStrip
          items={[
            { value: totals?.trabajando ?? '—', label: 'Trabajando', intent: totals?.trabajando ? 'success' : undefined },
            {
              value: totals?.esperando_persona ?? '—',
              label: 'Te esperan',
              intent: totals?.esperando_persona ? 'warning' : undefined,
              extras: ['Ciclos que piden datos, aprobación o confirmar el cierre'],
            },
            { value: counts?.sin_leer ?? '—', label: 'Sin leer', intent: counts?.sin_leer ? 'info' : undefined },
            {
              value: counts?.fallos_24h ?? '—',
              label: 'Fallos 24 h',
              intent: counts?.fallos_24h ? 'error' : undefined,
            },
            {
              value: totals ? `${totals.coste_hoy.toFixed(2)} $` : '—',
              label: 'IA hoy',
              extras: totals ? [`${totals.tokens_hoy.toLocaleString('es-ES')} tokens`] : undefined,
            },
          ]}
        />
        <Box sx={{ ml: 'auto' }}>
          <RefreshButton onClick={reload} />
        </Box>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 1.25, flexShrink: 0 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 5fr) minmax(0, 7fr)' },
          gap: 2,
          overflow: { xs: 'auto', lg: 'hidden' },
        }}
      >
        {/* ───────────── Agentes ───────────── */}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, minHeight: 0, overflow: { lg: 'auto' } }}>
          <Panel
            title={`En marcha${panel ? ` · ${panel.trabajos.length}` : ''}`}
          >
            {!panel ? (
              <Box sx={{ p: 3, textAlign: 'center' }}>
                <CircularProgress size={22} />
              </Box>
            ) : panel.trabajos.length === 0 ? (
              <Typography variant="body2" color="text.secondary" sx={{ px: 2, py: 2 }}>
                Ningún agente está trabajando ahora mismo.
              </Typography>
            ) : (
              panel.trabajos.map((j) => (
                <Box
                  key={`${j.tipo}-${j.id}-${j.agente}`}
                  onClick={() => openJob(j)}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 1.25,
                    px: 2,
                    py: 1,
                    cursor: 'pointer',
                    borderTop: `1px solid ${colors.border.subtle}`,
                    '&:first-of-type': { borderTop: 'none' },
                    '&:hover': { bgcolor: colors.background.secondary },
                  }}
                >
                  <Sonny seed={j.sonny || j.agente} mood={j.espera_persona ? 'te_espera' : j.estado === 'sleeping' ? 'pausado' : 'trabajando'} size={34} />
                  <Box sx={{ minWidth: 0, flex: 1 }}>
                    <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
                      {j.agente_nombre}
                    </Typography>
                    <Typography noWrap sx={{ fontSize: typeScale.caption, color: 'text.secondary' }} title={j.titulo}>
                      {j.titulo}
                    </Typography>
                  </Box>
                  <Chip
                    size="small"
                    color={j.espera_persona ? 'warning' : j.estado === 'sleeping' ? 'default' : 'success'}
                    variant={j.espera_persona ? 'filled' : 'outlined'}
                    label={j.estado_label}
                  />
                  {j.modo_prueba ? <Chip size="small" variant="outlined" label="prueba" /> : null}
                  <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary', width: 88, textAlign: 'right', whiteSpace: 'nowrap' }}>
                    {j.reanuda ? `reanuda ${sinceLabel(j.reanuda)}` : sinceLabel(j.desde)}
                  </Typography>
                </Box>
              ))
            )}
          </Panel>

          <Panel title={`Agentes${totals ? ` · ${totals.agentes}` : ''}`}>
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' },
                gap: 1,
                p: 1.25,
              }}
            >
              {(panel?.agentes || []).map((a) => (
                <AgentTile
                  key={a.slug}
                  a={a}
                  canChat={consultable.has(a.slug)}
                  opening={openingAgentSlug === a.slug}
                  onChat={() => void openChat(a.slug)}
                  onLaunch={() => {
                    const c = consultable.get(a.slug);
                    if (c) setLaunchAgent(c);
                  }}
                />
              ))}
              {panel && panel.agentes.length === 0 && (
                <Typography variant="body2" color="text.secondary" sx={{ p: 1 }}>
                  No tienes acceso a ningún agente todavía.
                </Typography>
              )}
            </Box>
          </Panel>
        </Box>

        {/* ───────────── Bandeja ───────────── */}
        <Panel
          title="Bandeja"
          action={
            tab !== 'historial' && (counts?.sin_leer ?? 0) > 0 ? (
              <CorporateButton
                size="small"
                colorVariant="toolbar"
                startIcon={<DoneAllIcon />}
                onClick={async () => {
                  await bandejaApi.markAllRead();
                  void loadTray();
                }}
              >
                Marcar todo leído
              </CorporateButton>
            ) : null
          }
        >
          <Box sx={{ px: 1.5, py: 1, borderBottom: `1px solid ${colors.border.subtle}`, overflowX: 'auto' }}>
            <ToggleButtonGroup
              size="small"
              exclusive
              value={tab}
              onChange={(_, v: Tab | null) => v && setTab(v)}
              sx={{ flexWrap: 'nowrap', '& .MuiToggleButton-root': { whiteSpace: 'nowrap', py: 0.25, px: 1.1 } }}
            >
              {TABS.map((t) => (
                <ToggleButton key={t.key} value={t.key}>
                  {t.label}
                  {t.count && counts && counts[t.count] ? ` · ${counts[t.count]}` : ''}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
          </Box>
          <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto' }}>
            {tab === 'historial' ? (
              <HistoryList items={history} onOpen={(it) => (it.run_id ? openRun(it.run_id) : it.agent_slug && openChat(it.agent_slug, it.slug))} />
            ) : notices === null ? (
              <Box sx={{ p: 4, textAlign: 'center' }}>
                <CircularProgress size={22} />
              </Box>
            ) : notices.length === 0 ? (
              <EmptyState
                icon={<InboxOutlinedIcon />}
                title="Bandeja vacía"
                description={
                  tab === 'todo'
                    ? 'Aquí aparecerán los avisos, dudas, problemas y trabajos terminados que te dejen los agentes.'
                    : 'No hay avisos en esta vista.'
                }
              />
            ) : (
              notices.map((n) => (
                <NoticeRow
                  key={n.id}
                  n={n}
                  open={openId === n.id}
                  onToggle={() => toggleOpen(n)}
                  onOpenTarget={() => openNoticeTarget(n)}
                  onMark={(p) => void patchNotice(n, p)}
                  onReplied={(upd) => setNotices((prev) => (prev || []).map((x) => (x.id === upd.id ? upd : x)))}
                  onError={setError}
                />
              ))
            )}
          </Box>
        </Panel>
      </Box>

      <AgentChatDrawer
        open={chatOpen}
        session={session}
        suggestions={suggestions}
        onClose={() => setChatOpen(false)}
        onSessionUpdate={setSession}
        onResetSession={handleResetChat}
        onActivityChange={reload}
        resetting={resetting}
      />
      <RunDrawer open={runDrawerOpen} runId={activeRunId} onClose={() => setRunDrawerOpen(false)} onChanged={reload} />
      <LaunchRunDialog
        agent={launchAgent}
        open={launchAgent !== null}
        onClose={() => setLaunchAgent(null)}
        onLaunched={(run) => {
          setLaunchAgent(null);
          navigate(`/app/inbox/runs/${run.id}`);
        }}
      />
    </PageShell>
  );
}

// ─────────────────────────── piezas ───────────────────────────

function AgentTile({
  a,
  canChat,
  opening,
  onChat,
  onLaunch,
}: {
  a: AgentPanelItem;
  canChat: boolean;
  opening: boolean;
  onChat: () => void;
  onLaunch: () => void;
}) {
  const meta = STATE_META[a.estado];
  const bits: string[] = [];
  if (a.ciclos_activos) bits.push(`${a.ciclos_activos} ciclo${a.ciclos_activos > 1 ? 's' : ''}`);
  if (a.esperando_persona) bits.push(`${a.esperando_persona} te espera${a.esperando_persona > 1 ? 'n' : ''}`);
  if (a.en_espera) bits.push(`${a.en_espera} en espera`);
  if (a.encargos) bits.push(`${a.encargos} encargo${a.encargos > 1 ? 's' : ''}`);
  if (a.mensajes_en_cola || a.mensajes_procesando) bits.push(`${a.mensajes_en_cola + a.mensajes_procesando} mensajes`);
  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        p: 1,
        pl: 1.25,
        border: `1px solid ${colors.border.subtle}`,
        borderLeft: `3px solid ${meta.color}`,
        borderRadius: '8px',
        opacity: a.activo ? 1 : 0.6,
        minWidth: 0,
      }}
    >
      <Sonny seed={a.sonny || a.slug} mood={a.activo ? sonnyForAgentState(a.estado) : 'pausado'} size={40} />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: 600 }} title={a.nombre}>
          {a.nombre}
        </Typography>
        <Typography noWrap sx={{ fontSize: typeScale.micro, color: 'text.secondary' }}>
          <Box component="span" sx={{ color: meta.color === colors.border.strong ? 'text.secondary' : meta.color, fontWeight: 600 }}>
            {a.estado === 'sin_saldo' && <EuroIcon sx={{ fontSize: 'inherit', verticalAlign: '-0.1em', mr: 0.25 }} />}
            {meta.label}
          </Box>
          {a.motivo && a.estado !== 'terminado'
            ? ` · ${a.motivo}`
            : bits.length
              ? ` · ${bits.join(' · ')}`
              : a.ultima_actividad
                ? ` · activo ${sinceLabel(a.ultima_actividad)}`
                : ''}
        </Typography>
      </Box>
      {canChat && (
        <Tooltip title="Iniciar consulta">
          <span>
            <IconButton size="small" onClick={onChat} disabled={opening || !a.activo} aria-label={`Consultar a ${a.nombre}`}>
              {opening ? <CircularProgress size={16} /> : <ChatOutlinedIcon fontSize="small" />}
            </IconButton>
          </span>
        </Tooltip>
      )}
      {canChat && a.ejecutable && (
        <Tooltip title="Lanzar ciclo">
          <span>
            <IconButton size="small" onClick={onLaunch} disabled={!a.activo} aria-label={`Lanzar ciclo de ${a.nombre}`}>
              <PlayCircleOutlineIcon fontSize="small" />
            </IconButton>
          </span>
        </Tooltip>
      )}
    </Box>
  );
}

function NoticeRow({
  n,
  open,
  onToggle,
  onOpenTarget,
  onMark,
  onReplied,
  onError,
}: {
  n: Notice;
  open: boolean;
  onToggle: () => void;
  onOpenTarget: () => void;
  onMark: (p: { leido?: boolean; archivado?: boolean }) => void;
  onReplied: (n: Notice) => void;
  onError: (m: string) => void;
}) {
  const [reply, setReply] = useState('');
  const [sending, setSending] = useState(false);
  const canReply = n.requiere_respuesta && !n.resuelto && Boolean(n.agente);
  const pending = !n.resuelto && (n.tipo === 'accion' || n.tipo === 'duda' || n.requiere_respuesta);
  const send = async () => {
    setSending(true);
    try {
      const r = await bandejaApi.reply(n.id, reply);
      setReply('');
      onReplied(r.aviso);
    } catch (err) {
      onError(errorMessage(err, 'No se pudo enviar la respuesta.'));
    } finally {
      setSending(false);
    }
  };
  return (
    <Box sx={{ borderBottom: `1px solid ${colors.border.subtle}`, bgcolor: open ? colors.background.secondary : undefined }}>
      <Box
        onClick={onToggle}
        sx={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 1.25,
          px: 2,
          py: 1.25,
          cursor: 'pointer',
          '&:hover': { bgcolor: colors.background.secondary },
        }}
      >
        <Box
          sx={{
            width: 8,
            height: 8,
            borderRadius: '50%',
            mt: 0.9,
            flexShrink: 0,
            bgcolor: n.leido ? 'transparent' : colors.primary.main,
          }}
        />
        <Typography sx={{ fontSize: 18, lineHeight: 1.2, width: 22, textAlign: 'center', flexShrink: 0 }}>{n.icono}</Typography>
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, minWidth: 0 }}>
            <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: n.leido ? 500 : 700, minWidth: 0 }} title={n.titulo}>
              {n.titulo}
            </Typography>
          </Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mt: 0.25, flexWrap: 'wrap' }}>
            <Chip size="small" color={KIND_COLOR[n.tipo]} variant="outlined" label={KIND_LABEL[n.tipo] || n.tipo} sx={{ height: 20 }} />
            {pending && <Chip size="small" color="warning" label="Pendiente" sx={{ height: 20 }} />}
            {n.respuesta && <Chip size="small" variant="outlined" label="Respondido" sx={{ height: 20 }} />}
            <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary' }} noWrap>
              {n.agente ? `${n.agente.icono || '🤖'} ${n.agente.nombre}` : 'Kiril'}
              {n.origen === 'sistema' && n.agente ? ' · automático' : ''}
            </Typography>
          </Box>
          {!open && n.cuerpo && (
            <Typography
              sx={{
                fontSize: typeScale.caption,
                color: 'text.secondary',
                mt: 0.5,
                display: '-webkit-box',
                WebkitLineClamp: 2,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
              }}
            >
              {n.cuerpo}
            </Typography>
          )}
        </Box>
        <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary', whiteSpace: 'nowrap', flexShrink: 0 }}>
          {sinceLabel(n.creado)}
        </Typography>
      </Box>
      <Collapse in={open} unmountOnExit>
        <Box sx={{ px: 2, pb: 1.5, pl: 7 }}>
          {n.cuerpo && (
            <Typography sx={{ fontSize: typeScale.body, whiteSpace: 'pre-wrap', mb: 1.25 }}>{n.cuerpo}</Typography>
          )}
          {n.respuesta && (
            <Alert severity="info" sx={{ mb: 1.25 }}>
              Tu respuesta: {n.respuesta}
            </Alert>
          )}
          {canReply && (
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', mb: 1.25 }}>
              <TextField
                size="small"
                fullWidth
                multiline
                minRows={2}
                placeholder={`Responde a ${n.agente?.nombre}…`}
                value={reply}
                onChange={(e) => setReply(e.target.value)}
              />
              <CorporateButton colorVariant="primary" size="small" loading={sending} disabled={!reply.trim()} onClick={send}>
                Responder
              </CorporateButton>
            </Box>
          )}
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
            {n.enlace && (
              <CorporateButton size="small" colorVariant="toolbar" startIcon={<OpenInNewIcon />} onClick={onOpenTarget}>
                {{ ciclo: 'Abrir ciclo', consulta: 'Abrir consulta', expediente: 'Abrir expediente', mensaje: 'Ver mensaje', tarea: 'Ver tarea' }[
                  n.enlace.tipo
                ] || 'Abrir'}
              </CorporateButton>
            )}
            <CorporateButton size="small" colorVariant="toolbar" startIcon={<MarkEmailUnreadOutlinedIcon />} onClick={() => onMark({ leido: false })}>
              Marcar no leído
            </CorporateButton>
            {n.archivado ? (
              <CorporateButton size="small" colorVariant="toolbar" startIcon={<UnarchiveOutlinedIcon />} onClick={() => onMark({ archivado: false })}>
                Recuperar
              </CorporateButton>
            ) : (
              <CorporateButton size="small" colorVariant="toolbar" startIcon={<ArchiveOutlinedIcon />} onClick={() => onMark({ archivado: true })}>
                Archivar
              </CorporateButton>
            )}
          </Box>
        </Box>
      </Collapse>
    </Box>
  );
}

const ITEM_TYPE_LABEL: Record<string, string> = {
  proc: 'Consulta',
  res: 'Registro',
  approval: 'Aprobación',
  input: 'Petición de datos',
  escalation: 'Escalado',
  close: 'Cierre propuesto',
};

function HistoryList({ items, onOpen }: { items: InboxItem[] | null; onOpen: (it: InboxItem) => void }) {
  if (items === null) {
    return (
      <Box sx={{ p: 4, textAlign: 'center' }}>
        <CircularProgress size={22} />
      </Box>
    );
  }
  if (items.length === 0) {
    return (
      <EmptyState
        icon={<HistoryOutlinedIcon />}
        title="Sin actividad"
        description="Cuando consultes a un agente o lances un ciclo, el historial aparecerá aquí."
      />
    );
  }
  return (
    <>
      {items.map((item) => (
        <Box
          key={item.id}
          onClick={() => onOpen(item)}
          sx={{
            display: 'flex',
            gap: 1.25,
            px: 2,
            py: 1,
            cursor: item.agent_slug || item.run_id ? 'pointer' : 'default',
            borderBottom: `1px solid ${colors.border.subtle}`,
            opacity: item.resolved ? 0.8 : 1,
            '&:hover': { bgcolor: colors.background.secondary },
          }}
        >
          <Typography sx={{ fontSize: 16, width: 22, textAlign: 'center' }}>{item.icon}</Typography>
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography noWrap sx={{ fontSize: typeScale.body, fontWeight: 600 }}>
              {item.title}
            </Typography>
            <Typography noWrap sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>
              {ITEM_TYPE_LABEL[item.item_type] ?? item.item_type}
              {item.agent_name ? ` · ${item.agent_name}` : ''} · {item.description}
            </Typography>
          </Box>
          <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary', whiteSpace: 'nowrap' }}>{item.when_label}</Typography>
        </Box>
      ))}
    </>
  );
}
