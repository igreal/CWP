/** CWP10 · Tickets: seguimiento de trabajo entre equipos (sustituto de Jira).
 * Tablero Kanban con drag&drop (dnd-kit), backlog con sprints, lista y automatismos.
 * Estilo corporativo: PageShell/PageHeader, Paper outlined, Table/Dialog/Drawer de MUI. */
import {
  Alert,
  Avatar,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Drawer,
  IconButton,
  Menu,
  MenuItem,
  Paper,
  Snackbar,
  Switch,
  Tab,
  Tabs,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from '@mui/material';
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import type { DragEndEvent, DragStartEvent } from '@dnd-kit/core';
import {
  Bug,
  CheckSquare,
  Clock,
  DotsThree,
  DownloadSimple,
  Flag,
  Gauge,
  HourglassMedium,
  Kanban,
  Lightning,
  Link as LinkIcon,
  ListBullets,
  ListChecks,
  Paperclip,
  Play,
  Plus,
  Robot,
  Rocket,
  Sparkle,
  Star,
  Stop,
  Trash,
  User,
} from '@phosphor-icons/react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { PageHeader, PageShell, KpiStrip } from '../components/ui';
import { AreaChart, BarList, Donut } from '../components/charts/Charts';
import { Sankey } from '../components/charts/Sankey';
import { colors } from '../theme/designTokens';
import {
  BoardColumn,
  MetricsAging,
  MetricsFlow,
  MetricsMapa,
  MetricsProductivity,
  MetricsQuality,
  MetricsSummary,
  SlaClock,
  TicketCalendar,
  TicketDestination,
  TicketGroup,
  TicketInfo,
  TicketProject,
  TicketQueue,
  TicketSlaPolicy,
  ticketsApi,
} from '../services/ticketsApi';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';
import { useAuth } from '../contexts/AuthContext';

// ─────────────────────────── vocabulario ───────────────────────────

const TYPE_ICON: Record<string, typeof Bug> = {
  bug: Bug,
  incidencia: Lightning,
  historia: Sparkle,
  epica: Rocket,
  tarea: CheckSquare,
};
const TYPE_LABEL: Record<string, string> = {
  tarea: 'Tarea', incidencia: 'Incidencia', historia: 'Historia', epica: 'Épica', bug: 'Bug',
};
const PRIO: Record<string, { label: string; color: 'default' | 'info' | 'warning' | 'error' }> = {
  baja: { label: 'Baja', color: 'default' },
  normal: { label: 'Normal', color: 'info' },
  alta: { label: 'Alta', color: 'warning' },
  critica: { label: 'Crítica', color: 'error' },
};
const GROUP_COLOR: Record<string, string> = {
  abierto: 'info.main',
  pausa: 'warning.main',
  hecho: 'success.main',
  cancelado: 'text.disabled',
};
const SLA_ESTADO: Record<string, { label: string; color: 'default' | 'info' | 'warning' | 'error' | 'success' }> = {
  en_curso: { label: 'En curso', color: 'info' },
  aviso: { label: 'Aviso', color: 'warning' },
  escalado: { label: 'Escalado', color: 'error' },
  incumplido: { label: 'Incumplido', color: 'error' },
  cumplido: { label: 'Cumplido', color: 'success' },
};
const LINK_LABEL: Record<string, string> = {
  duplica: 'duplica', relacionada: 'relacionada', causa_raiz: 'causa raíz',
  recurrencia: 'recurrencia', cambio: 'cambio', padre: 'padre',
};
const SPRINT_LABEL: Record<string, string> = { futuro: 'Futuro', activo: 'Activo', cerrado: 'Cerrado' };
const SPRINT_COLOR: Record<string, 'default' | 'success'> = { futuro: 'default', activo: 'success', cerrado: 'default' };
const TRIGGERS: Record<string, string> = {
  al_crear: 'Al crear', al_transicionar: 'Al transicionar',
  al_asignar: 'Al asignar', al_comentar: 'Al comentar',
  al_reabrir: 'Al reabrir', al_vencer: 'Al vencer (fecha límite)',
  sla_riesgo: 'SLA en riesgo', sla_incumplido: 'SLA incumplido',
  programado: 'Programado (barrido)',
};
const COND_FIELDS: Record<string, string> = {
  tipo: 'Tipo', prioridad: 'Prioridad', estado: 'Estado',
  estado_destino: 'Estado destino', categoria: 'Categoría', subcategoria: 'Subcategoría',
  servicio: 'Servicio', canal: 'Canal', cliente: 'Cliente', proveedor: 'Proveedor',
  ubicacion: 'Ubicación', impacto: 'Impacto', urgencia: 'Urgencia',
  asignado_tipo: 'Asignado (tipo)', asignado: 'Asignado', sin_asignar: 'Sin asignar',
  sla_estado: 'Estado SLA', vencido: 'Vencido', etiqueta: 'Etiqueta',
  titulo_contiene: 'Título contiene', reopened_count: 'Nº reaperturas',
  dias_sin_actualizar: 'Días sin actualizar', dias_en_estado: 'Días en el estado',
  resolucion: 'Código resolución', motivo_reapertura: 'Motivo reapertura',
};
const COND_OPS: Record<string, string> = {
  es: '=', no_es: '≠', contiene: 'contiene', no_contiene: 'no contiene',
  en: 'en (lista)', mayor: '>', menor: '<', vacio: 'vacío', no_vacio: 'no vacío',
};
const ACTION_TYPES: Record<string, string> = {
  asignar: 'Asignar a equipo', asignar_agente: 'Asignar a agente',
  editar_campo: 'Editar campo', escalar: 'Escalar', transicionar: 'Transicionar',
  etiquetar: 'Etiquetar', comentar: 'Comentar', notificar_usuario: 'Notificar',
  enviar_bus: 'Enviar al bus', vincular: 'Vincular', crear_subtarea: 'Crear subtarea',
  pausar_sla: 'Pausar SLA', reanudar_sla: 'Reanudar SLA',
};
const ASSIGN_STRATEGIES: Record<string, string> = {
  round_robin: 'Turno rotativo', menos_carga: 'Menos cargado',
  aleatorio: 'Aleatorio', capacidad: 'Por capacidad', por_skill: 'Por habilidad',
};

function when(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function fmtMin(min: number | null | undefined): string {
  if (min == null) return '—';
  if (min < 60) return `${Math.round(min)} min`;
  if (min < 60 * 24) return `${(min / 60).toFixed(1)} h`;
  return `${(min / 60 / 24).toFixed(1)} d`;
}

function fmtSeg(seg: number | null | undefined): string {
  return fmtMin(seg != null ? seg / 60 : null);
}

function SlaClockChip({ label, clock }: { label: string; clock: SlaClock | null | undefined }) {
  if (!clock) return null;
  const st = SLA_ESTADO[clock.estado] || SLA_ESTADO.en_curso;
  return (
    <Tooltip
      title={`${label}: ${fmtMin(clock.consumido_min)} de ${fmtMin(clock.objetivo_min)}` +
        (clock.limite ? ` · límite ${when(clock.limite)}` : '') +
        (clock.objetivo_inicial_min && clock.objetivo_inicial_min !== clock.objetivo_min
          ? ` (objetivo original ${fmtMin(clock.objetivo_inicial_min)})` : '')}
    >
      <Chip
        size="small" variant="outlined" color={st.color}
        icon={<Gauge size={13} weight="bold" />}
        label={`${label} ${Math.round(clock.pct)}% · ${st.label}`}
      />
    </Tooltip>
  );
}

function SlaBadges({ ticket }: { ticket: TicketInfo }) {
  const sla = ticket.sla;
  if (!sla || (!sla.respuesta && !sla.resolucion)) return null;
  return (
    <Box sx={{ display: 'inline-flex', gap: 0.5, flexWrap: 'wrap', alignItems: 'center' }}>
      <SlaClockChip label="SLA resp." clock={sla.respuesta} />
      <SlaClockChip label="SLA resol." clock={sla.resolucion} />
      {sla.pausado && (
        <Chip size="small" variant="outlined" color="warning"
          icon={<HourglassMedium size={13} weight="bold" />} label="reloj pausado" />
      )}
    </Box>
  );
}

function TypeChip({ value }: { value: string }) {
  const Icon = TYPE_ICON[value] || CheckSquare;
  return (
    <Chip
      size="small" variant="outlined"
      icon={<Icon size={14} weight="bold" />}
      label={TYPE_LABEL[value] || value}
    />
  );
}

function PriorityChip({ value }: { value: string }) {
  const p = PRIO[value] || PRIO.normal;
  return (
    <Chip
      size="small" variant="outlined" color={p.color}
      icon={<Flag size={14} weight="bold" />}
      label={p.label}
    />
  );
}

function AssigneeText({ ticket }: { ticket: TicketInfo }) {
  if (!ticket.asignado) {
    return <Typography variant="caption" color="text.secondary">Sin asignar</Typography>;
  }
  const Icon = ticket.asignado_tipo === 'agente' ? Robot : User;
  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, color: 'text.secondary' }}>
      <Icon size={14} weight="bold" />
      <Typography variant="caption" color="text.secondary">{ticket.asignado}</Typography>
    </Box>
  );
}

// ─────────────────────────── tarjeta / columna del tablero ───────────────────────────

function TicketCardBody({ ticket }: { ticket: TicketInfo }) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
        <Typography variant="caption" sx={{ fontFamily: 'monospace' }} color="text.secondary">
          {ticket.codigo}
        </Typography>
        <PriorityChip value={ticket.prioridad} />
      </Box>
      <Typography variant="body2" sx={{ lineHeight: 1.35 }}>{ticket.titulo}</Typography>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
        <TypeChip value={ticket.tipo} />
        <AssigneeText ticket={ticket} />
      </Box>
      <SlaBadges ticket={ticket} />
    </Box>
  );
}

function BoardCard({ ticket, canEdit, onOpen }: { ticket: TicketInfo; canEdit: boolean; onOpen: (id: string) => void }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: ticket.id, disabled: !canEdit });
  return (
    <Paper
      ref={setNodeRef}
      variant="outlined"
      {...listeners}
      {...attributes}
      onClick={() => onOpen(ticket.id)}
      sx={{
        p: 1.5,
        cursor: canEdit ? 'grab' : 'pointer',
        opacity: isDragging ? 0.35 : 1,
        touchAction: 'none',
        '&:hover': { borderColor: 'text.secondary' },
      }}
    >
      <TicketCardBody ticket={ticket} />
    </Paper>
  );
}

function BoardColumnView({ col, tickets, canEdit, onOpen }: {
  col: { id: string; nombre: string; grupo: string };
  tickets: TicketInfo[];
  canEdit: boolean;
  onOpen: (id: string) => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: col.id });
  return (
    <Paper
      variant="outlined"
      sx={{
        minWidth: 264,
        width: 264,
        flexShrink: 0,
        display: 'flex',
        flexDirection: 'column',
        bgcolor: 'background.default',
        borderColor: isOver ? 'primary.main' : 'divider',
        transition: 'border-color 120ms',
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.5, py: 1, borderBottom: 1, borderColor: 'divider' }}>
        <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: GROUP_COLOR[col.grupo] || 'text.disabled' }} />
        <Typography variant="body2" fontWeight={600}>{col.nombre}</Typography>
        <Chip size="small" label={tickets.length} sx={{ ml: 'auto', height: 20 }} />
      </Box>
      <Box
        ref={setNodeRef}
        sx={{ p: 1, display: 'flex', flexDirection: 'column', gap: 1, minHeight: 120, flex: 1 }}
      >
        {tickets.map((t) => (
          <BoardCard key={t.id} ticket={t} canEdit={canEdit} onOpen={onOpen} />
        ))}
      </Box>
    </Paper>
  );
}

// ─────────────────────────── página ───────────────────────────

export function TicketsPage() {
  const navigate = useNavigate();
  const { ticketId } = useParams<{ ticketId?: string }>();
  const { user, access } = useAuth();
  const canEdit = canEditPage('tickets', user, access);

  const [projects, setProjects] = useState<TicketProject[]>([]);
  const [projectKey, setProjectKey] = useState<string>('');
  const [boardCols, setBoardCols] = useState<BoardColumn[]>([]);
  const [sprintActivo, setSprintActivo] = useState<{ id: string; nombre: string } | null>(null);
  const [tickets, setTickets] = useState<TicketInfo[]>([]);
  const [destinations, setDestinations] = useState<TicketDestination[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<'tablero' | 'cuadros' | 'backlog' | 'lista' | 'informes' | 'sla' | 'automatismos'>('tablero');
  const [boardMode, setBoardMode] = useState<'kanban' | 'tabla'>(() =>
    localStorage.getItem('cwp_tickets_board_mode') === 'tabla' ? 'tabla' : 'kanban');
  const [filtro, setFiltro] = useState('');
  const [queues, setQueues] = useState<TicketQueue[]>([]);
  const [queueId, setQueueId] = useState('');
  const [queueRows, setQueueRows] = useState<TicketInfo[] | null>(null);
  const [detail, setDetail] = useState<TicketInfo | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [sprintOpen, setSprintOpen] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [dragging, setDragging] = useState<TicketInfo | null>(null);
  const [pendingTransition, setPendingTransition] = useState<{ ticket: TicketInfo; estado: string; grupo: string } | null>(null);

  const project = useMemo(() => projects.find((p) => p.clave === projectKey) || null, [projects, projectKey]);

  const reload = useCallback(async () => {
    try {
      const projs = await ticketsApi.projects();
      setProjects(projs);
      const key = projectKey || projs[0]?.clave || '';
      if (!projectKey && key) setProjectKey(key);
      if (key) {
        const [bv, list] = await Promise.all([
          ticketsApi.board(key),
          ticketsApi.list({ proyecto: key, scope: 'todos', limite: 500 }),
        ]);
        setBoardCols(bv.columnas);
        setSprintActivo(bv.sprint_activo ? { id: bv.sprint_activo.id, nombre: bv.sprint_activo.nombre } : null);
        setTickets(list);
      } else {
        setBoardCols([]);
        setTickets([]);
      }
      setError('');
    } catch (exc) {
      setError(errorMessage(exc));
    } finally {
      setLoading(false);
    }
  }, [projectKey]);

  useEffect(() => { setLoading(true); reload(); }, [reload]);
  useEffect(() => { ticketsApi.destinations().then(setDestinations).catch(() => {}); }, []);

  // Colas del proyecto + evaluación de la cola elegida en la pestaña «Lista».
  useEffect(() => {
    if (!projectKey) { setQueues([]); return; }
    ticketsApi.queues(projectKey).then(setQueues).catch(() => {});
  }, [projectKey]);
  useEffect(() => {
    if (!queueId) { setQueueRows(null); return; }
    ticketsApi.queueTickets(queueId)
      .then((r) => setQueueRows(r.items))
      .catch((exc) => { fail(exc); setQueueRows([]); });
  }, [queueId]);

  // Detalle: /app/tickets/:ticketId
  useEffect(() => {
    if (!ticketId) { setDetail(null); return; }
    ticketsApi.get(ticketId).then(setDetail).catch(() => navigate('/app/tickets', { replace: true }));
  }, [ticketId, navigate]);

  const openTicket = (id: string) => navigate(`/app/tickets/${id}`);
  const closeTicket = () => navigate('/app/tickets');
  const fail = (exc: unknown) => setError(errorMessage(exc));

  const filtered = useMemo(() => {
    if (!filtro.trim()) return tickets;
    const low = filtro.toLowerCase();
    return tickets.filter((t) =>
      t.codigo.toLowerCase().includes(low) || t.titulo.toLowerCase().includes(low));
  }, [tickets, filtro]);

  const boardTickets = useMemo(() => boardCols.flatMap((c) => c.tickets), [boardCols]);

  // Filtros + agrupación del modo tabla del tablero.
  const [tblGroupBy, setTblGroupBy] = useState<'none' | 'tipo' | 'estado' | 'prioridad' | 'asignado'>('tipo');
  const [tblTipo, setTblTipo] = useState('');
  const [tblPrio, setTblPrio] = useState('');
  const [tblEstado, setTblEstado] = useState('');
  const [tblAsig, setTblAsig] = useState('');

  const asignados = useMemo(() => {
    const s = new Set<string>();
    for (const t of boardTickets) s.add(t.asignado || 'Sin asignar');
    return [...s].sort();
  }, [boardTickets]);

  const boardRows = useMemo(() => {
    return boardTickets.filter((t) => {
      if (tblEstado && t.estado !== tblEstado) return false;
      if (tblTipo && t.tipo !== tblTipo) return false;
      if (tblPrio && t.prioridad !== tblPrio) return false;
      if (tblAsig && (t.asignado || 'Sin asignar') !== tblAsig) return false;
      if (filtro.trim() &&
          !t.codigo.toLowerCase().includes(filtro.toLowerCase()) &&
          !t.titulo.toLowerCase().includes(filtro.toLowerCase()))
        return false;
      return true;
    });
  }, [boardTickets, filtro, tblTipo, tblPrio, tblEstado, tblAsig]);

  const boardGroups = useMemo((): [string, TicketInfo[]][] => {
    if (tblGroupBy === 'none') return [['', boardRows]];
    const key = (t: TicketInfo): string => {
      switch (tblGroupBy) {
        case 'tipo': return TYPE_LABEL[t.tipo] || t.tipo;
        case 'estado': return project?.workflow.estados.find((s) => s.id === t.estado)?.nombre || t.estado;
        case 'prioridad': return PRIO[t.prioridad]?.label || t.prioridad;
        case 'asignado': return t.asignado || 'Sin asignar';
        default: return '';
      }
    };
    const order: string[] = [];
    const map = new Map<string, TicketInfo[]>();
    for (const t of boardRows) {
      const k = key(t);
      if (!map.has(k)) { map.set(k, []); order.push(k); }
      map.get(k)!.push(t);
    }
    return order.map((k) => [k, map.get(k)!]);
  }, [boardRows, tblGroupBy, project]);

  const backlog = useMemo(() => filtered.filter((t) => !t.sprint_id), [filtered]);
  const bySprint = useMemo(() => {
    const map = new Map<string, TicketInfo[]>();
    for (const t of filtered) if (t.sprint_id) map.set(t.sprint_id, [...(map.get(t.sprint_id) || []), t]);
    return map;
  }, [filtered]);

  // ── drag & drop ──
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const onDragStart = (e: DragStartEvent) => {
    const t = tickets.find((x) => x.id === e.active.id) || null;
    setDragging(t);
  };

  /** Decide si la transición necesita diálogo (resolver → código; reabrir → motivo). */
  const requestTransition = useCallback((ticket: TicketInfo, estado: string, grupoDestino?: string) => {
    const destinoGrupo = grupoDestino
      || boardCols.find((c) => c.id === estado)?.grupo
      || project?.workflow.estados.find((s) => s.id === estado)?.grupo
      || 'abierto';
    const cerrado = ticket.estado_grupo === 'hecho' || ticket.estado_grupo === 'cancelado';
    const reabre = cerrado && (destinoGrupo === 'abierto' || destinoGrupo === 'pausa');
    const resuelve = destinoGrupo === 'hecho' && !cerrado;
    if (reabre || resuelve) {
      setPendingTransition({ ticket, estado, grupo: destinoGrupo });
      return true; // el diálogo continúa
    }
    return false; // transición directa
  }, [boardCols, project]);

  const onDragEnd = async (e: DragEndEvent) => {
    setDragging(null);
    const destino = e.over?.id ? String(e.over.id) : null;
    const t = tickets.find((x) => x.id === e.active.id);
    if (!destino || !t || t.estado === destino) return;
    // Resolver/reabrir exige dato catalogado: el diálogo lo pide en vez de mover.
    if (requestTransition(t, destino)) return;
    // Optimista: mueve la tarjeta en el tablero ya.
    setBoardCols((cols) => cols.map((c) => ({
      ...c,
      tickets: c.id === destino
        ? [...c.tickets.filter((x) => x.id !== t.id), t]
        : c.tickets.filter((x) => x.id !== t.id),
    })));
    try {
      await ticketsApi.transition(t.id, destino);
      setNotice(`Ticket movido a «${boardCols.find((c) => c.id === destino)?.nombre || destino}»`);
      reload();
    } catch (exc) {
      fail(exc);
      reload(); // rollback
    }
  };

  return (
    <PageShell>
      <PageHeader
        eyebrow="Mi trabajo"
        title="Tickets"
        subtitle="Seguimiento de trabajo entre equipos, personas y agentes. El tablero, los sprints y los automatismos conviven con el bus de agentes."
        actions={
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
            {canEdit && (
              <>
                <Button variant="outlined" startIcon={<Play size={16} weight="bold" />} onClick={() => setSprintOpen(true)} disabled={!project}>
                  Sprint
                </Button>
                <Button variant="contained" startIcon={<Plus size={16} weight="bold" />} onClick={() => setCreateOpen(true)} disabled={!project}>
                  Nuevo ticket
                </Button>
              </>
            )}
          </Box>
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {loading ? (
        <CircularProgress />
      ) : !projects.length ? (
        <EmptyProjects canEdit={canEdit} onCreated={(p) => { setProjectKey(p.clave); reload(); }} />
      ) : (
        <>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap', mb: 2 }}>
            <TextField
              select size="small" label="Proyecto" value={projectKey}
              onChange={(e) => setProjectKey(e.target.value)}
              sx={{ minWidth: 240 }}
            >
              {projects.map((p) => (
                <MenuItem key={p.id} value={p.clave}>{p.clave} · {p.nombre}</MenuItem>
              ))}
            </TextField>
            <TextField
              size="small" placeholder="Buscar por código o título…"
              value={filtro} onChange={(e) => setFiltro(e.target.value)}
              sx={{ minWidth: 240 }}
            />
            {project && (
              <Typography variant="caption" color="text.secondary">
                {project.tickets} ticket{project.tickets === 1 ? '' : 's'}
                {sprintActivo ? ` · sprint activo: ${sprintActivo.nombre}` : ' · sin sprint activo'}
              </Typography>
            )}
          </Box>

          <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
            <Tab value="tablero" label="Tablero" />
            <Tab value="cuadros" label="Cuadros" />
            <Tab value="backlog" label="Backlog y sprints" />
            <Tab value="lista" label="Lista" />
            <Tab value="informes" label="Informes" />
            <Tab value="sla" label="SLA" />
            <Tab value="automatismos" label="Automatismos" />
          </Tabs>

          {tab === 'tablero' && (
            <Box>
              <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1.5 }}>
                <ToggleButtonGroup
                  size="small" exclusive value={boardMode}
                  onChange={(_, v: 'kanban' | 'tabla' | null) => {
                    if (!v) return;
                    setBoardMode(v);
                    try { localStorage.setItem('cwp_tickets_board_mode', v); } catch { /* noop */ }
                  }}
                  sx={{ '& .MuiToggleButton-root': { py: 0.25, px: 1.25, gap: 0.75, textTransform: 'none' } }}
                >
                  <ToggleButton value="kanban"><Kanban size={16} weight="bold" /> Kanban</ToggleButton>
                  <ToggleButton value="tabla"><ListBullets size={16} weight="bold" /> Tabla</ToggleButton>
                </ToggleButtonGroup>
              </Box>
              {boardMode === 'kanban' ? (
                <DndContext sensors={sensors} onDragStart={onDragStart} onDragEnd={onDragEnd}>
                  <Box sx={{ display: 'flex', gap: 1.5, overflowX: 'auto', pb: 2 }}>
                    {boardCols.map((col) => (
                      <BoardColumnView
                        key={col.id} col={col}
                        tickets={col.tickets}
                        canEdit={canEdit}
                        onOpen={openTicket}
                      />
                    ))}
                  </Box>
                  <DragOverlay>
                    {dragging ? (
                      <Paper variant="outlined" sx={{ p: 1.5, width: 264, opacity: 0.9 }}>
                        <TicketCardBody ticket={dragging} />
                      </Paper>
                    ) : null}
                  </DragOverlay>
                </DndContext>
              ) : (
                <Box>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.5, flexWrap: 'wrap' }}>
                    <TextField select size="small" label="Agrupar" value={tblGroupBy}
                      onChange={(e) => setTblGroupBy(e.target.value as typeof tblGroupBy)}
                      sx={{ minWidth: 140 }}>
                      <MenuItem value="none"><em>Sin agrupar</em></MenuItem>
                      <MenuItem value="tipo">Tipo</MenuItem>
                      <MenuItem value="estado">Estado</MenuItem>
                      <MenuItem value="prioridad">Prioridad</MenuItem>
                      <MenuItem value="asignado">Asignado</MenuItem>
                    </TextField>
                    <TextField select size="small" label="Estado" value={tblEstado}
                      onChange={(e) => setTblEstado(e.target.value)} sx={{ minWidth: 130 }}>
                      <MenuItem value=""><em>Todos</em></MenuItem>
                      {(project?.workflow.estados || []).map((s) => (
                        <MenuItem key={s.id} value={s.id}>{s.nombre}</MenuItem>
                      ))}
                    </TextField>
                    <TextField select size="small" label="Tipo" value={tblTipo}
                      onChange={(e) => setTblTipo(e.target.value)} sx={{ minWidth: 120 }}>
                      <MenuItem value=""><em>Todos</em></MenuItem>
                      {Object.entries(TYPE_LABEL).map(([k, v]) => (
                        <MenuItem key={k} value={k}>{v}</MenuItem>
                      ))}
                    </TextField>
                    <TextField select size="small" label="Prioridad" value={tblPrio}
                      onChange={(e) => setTblPrio(e.target.value)} sx={{ minWidth: 120 }}>
                      <MenuItem value=""><em>Todas</em></MenuItem>
                      {Object.entries(PRIO).map(([k, v]) => (
                        <MenuItem key={k} value={k}>{v.label}</MenuItem>
                      ))}
                    </TextField>
                    <TextField select size="small" label="Asignado" value={tblAsig}
                      onChange={(e) => setTblAsig(e.target.value)} sx={{ minWidth: 150 }}>
                      <MenuItem value=""><em>Todos</em></MenuItem>
                      {asignados.map((a) => (
                        <MenuItem key={a} value={a}>{a}</MenuItem>
                      ))}
                    </TextField>
                    {(tblEstado || tblTipo || tblPrio || tblAsig) && (
                      <Button size="small" onClick={() => { setTblEstado(''); setTblTipo(''); setTblPrio(''); setTblAsig(''); }}>
                        Limpiar
                      </Button>
                    )}
                  </Box>
                  {boardGroups.map(([label, rows]) => (
                    <Box key={label || 'todos'} sx={{ mb: tblGroupBy !== 'none' ? 2 : 0 }}>
                      {tblGroupBy !== 'none' && (
                        <Typography variant="caption" color="text.secondary"
                          sx={{ display: 'block', mb: 0.5, fontWeight: 600, textTransform: 'uppercase', letterSpacing: 0.5 }}>
                          {label} · {rows.length}
                        </Typography>
                      )}
                      <TicketTable rows={rows} onOpen={openTicket} showEstado={tblGroupBy !== 'estado'} />
                    </Box>
                  ))}
                </Box>
              )}
            </Box>
          )}

          {tab === 'backlog' && project && (
            <Box>
              {(project.sprints || []).map((sp) => (
                <Box key={sp.id} sx={{ mb: 3 }}>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 1 }}>
                    <Typography variant="subtitle1" fontWeight={600}>{sp.nombre}</Typography>
                    <Chip size="small" color={SPRINT_COLOR[sp.estado] || 'default'} label={SPRINT_LABEL[sp.estado] || sp.estado} />
                    {sp.objetivo && (
                      <Typography variant="caption" color="text.secondary">{sp.objetivo}</Typography>
                    )}
                    <Box sx={{ ml: 'auto', display: 'flex', gap: 1 }}>
                      {canEdit && sp.estado === 'futuro' && (
                        <Button size="small" variant="outlined" startIcon={<Play size={14} weight="bold" />}
                          onClick={() => ticketsApi.startSprint(sp.id).then(reload).catch(fail)}>
                          Arrancar
                        </Button>
                      )}
                      {canEdit && sp.estado === 'activo' && (
                        <Button size="small" variant="outlined" startIcon={<Stop size={14} weight="bold" />}
                          onClick={() => ticketsApi.closeSprint(sp.id).then(reload).catch(fail)}>
                          Cerrar
                        </Button>
                      )}
                    </Box>
                  </Box>
                  <TicketTable rows={bySprint.get(sp.id) || []} onOpen={openTicket} />
                </Box>
              ))}
              <Box>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
                  <ListChecks size={18} weight="bold" />
                  <Typography variant="subtitle1" fontWeight={600}>Backlog</Typography>
                  <Chip size="small" label={backlog.length} sx={{ height: 20 }} />
                </Box>
                <TicketTable
                  rows={backlog} onOpen={openTicket}
                  sprints={(project.sprints || []).filter((s) => s.estado !== 'cerrado')}
                  canEdit={canEdit}
                  onMoved={reload} onError={fail}
                />
              </Box>
            </Box>
          )}

          {tab === 'cuadros' && (
            <DashboardsPanel project={project} onOpen={openTicket} onError={fail} />
          )}

          {tab === 'lista' && (
            <Box>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 1.5, flexWrap: 'wrap' }}>
                <TextField
                  select size="small" label="Cola" value={queueId}
                  onChange={(e) => setQueueId(e.target.value)}
                  sx={{ minWidth: 240 }}
                >
                  <MenuItem value=""><em>Todos los tickets</em></MenuItem>
                  {queues.map((q) => (
                    <MenuItem key={q.id} value={q.id}>
                      {q.nombre}{q.sistema ? ' (sistema)' : ''}
                    </MenuItem>
                  ))}
                </TextField>
                {queueId && queueRows && (
                  <Typography variant="caption" color="text.secondary">
                    {queueRows.length} ticket{queueRows.length === 1 ? '' : 's'} en la cola
                  </Typography>
                )}
              </Box>
              {queueId && queueRows === null ? (
                <CircularProgress size={24} />
              ) : (
                <TicketTable rows={queueId ? (queueRows || []) : filtered} onOpen={openTicket} showEstado />
              )}
            </Box>
          )}

          {tab === 'informes' && (
            <ReportsPanel project={project} onError={fail} />
          )}

          {tab === 'sla' && project && (
            <SlaPanel project={project} canEdit={canEdit} onChanged={reload} onError={fail} onNotice={setNotice} />
          )}

          {tab === 'automatismos' && project && (
            <AutomationsPanel project={project} canEdit={canEdit} onChanged={reload} onError={fail} onNotice={setNotice} />
          )}
        </>
      )}

      {/* detalle lateral */}
      <TicketDetailDrawer
        ticket={detail}
        project={project}
        destinations={destinations}
        canEdit={canEdit}
        onClose={closeTicket}
        onChanged={() => { reload(); if (ticketId) ticketsApi.get(ticketId).then(setDetail).catch(() => {}); }}
        onError={fail}
        requestTransition={requestTransition}
      />

      <TransitionDialog
        pending={pendingTransition}
        project={project}
        onClose={() => setPendingTransition(null)}
        onDone={() => {
          setPendingTransition(null);
          reload();
          if (ticketId) ticketsApi.get(ticketId).then(setDetail).catch(() => {});
        }}
        onError={(exc) => { setPendingTransition(null); fail(exc); reload(); }}
      />

      <CreateTicketDialog
        open={createOpen} onClose={() => setCreateOpen(false)}
        projects={projects} projectKey={projectKey}
        destinations={destinations}
        onCreated={(t) => { setCreateOpen(false); reload(); openTicket(t.id); }}
        onError={fail}
      />
      <SprintDialog
        open={sprintOpen} onClose={() => setSprintOpen(false)}
        project={project} onDone={reload} onError={fail}
      />

      <Snackbar open={!!notice} autoHideDuration={3000} onClose={() => setNotice('')}>
        <Alert severity="success" variant="filled" onClose={() => setNotice('')}>{notice}</Alert>
      </Snackbar>
    </PageShell>
  );
}

// ─────────────────────────── vacío / tabla ───────────────────────────

function EmptyProjects({ canEdit, onCreated }: { canEdit: boolean; onCreated: (p: TicketProject) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <Paper variant="outlined" sx={{ p: 6, textAlign: 'center' }}>
      <ListChecks size={40} weight="duotone" style={{ opacity: 0.4 }} />
      <Typography color="text.secondary" sx={{ mt: 1, mb: 2 }}>
        No hay proyectos de tickets todavía.
      </Typography>
      {canEdit && (
        <Button variant="contained" startIcon={<Plus size={16} weight="bold" />} onClick={() => setOpen(true)}>
          Crear proyecto
        </Button>
      )}
      <NewProjectDialog open={open} onClose={() => setOpen(false)} onCreated={onCreated} />
    </Paper>
  );
}

function TicketTable({ rows, onOpen, showEstado = false, sprints = [], canEdit = false, onMoved, onError }: {
  rows: TicketInfo[];
  onOpen: (id: string) => void;
  showEstado?: boolean;
  sprints?: { id: string; nombre: string; estado: string }[];
  canEdit?: boolean;
  onMoved?: () => void;
  onError?: (e: unknown) => void;
}) {
  const [menuFor, setMenuFor] = useState<{ el: HTMLElement; ticket: TicketInfo } | null>(null);

  if (!rows.length) {
    return (
      <Typography variant="body2" color="text.secondary" sx={{ py: 2 }}>
        Sin tickets.
      </Typography>
    );
  }
  return (
    <Paper variant="outlined">
      {rows.map((t) => (
        <Box
          key={t.id}
          onClick={() => onOpen(t.id)}
          sx={{
            display: 'grid',
            gridTemplateColumns: {
              xs: '1fr',
              md: showEstado ? '110px 1fr 130px 120px 120px 170px 130px 40px' : '110px 1fr 130px 120px 170px 130px 40px',
            },
            gap: 2,
            alignItems: 'center',
            px: 2,
            py: 1.25,
            cursor: 'pointer',
            borderBottom: 1,
            borderColor: 'divider',
            '&:last-of-type': { borderBottom: 0 },
            '&:hover': { bgcolor: 'action.hover' },
          }}
        >
          <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>{t.codigo}</Typography>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="body2" noWrap>{t.titulo}</Typography>
          </Box>
          <TypeChip value={t.tipo} />
          <PriorityChip value={t.prioridad} />
          {showEstado && <Chip size="small" variant="outlined" label={t.estado.replace(/_/g, ' ')} />}
          <AssigneeText ticket={t} />
          <Typography variant="caption" color="text.secondary">{when(t.actualizado)}</Typography>
          <Box>
            {sprints.length > 0 && canEdit && (
              <IconButton size="small" onClick={(e) => { e.stopPropagation(); setMenuFor({ el: e.currentTarget, ticket: t }); }}>
                <DotsThree size={18} weight="bold" />
              </IconButton>
            )}
          </Box>
        </Box>
      ))}
      <Menu
        open={!!menuFor}
        anchorEl={menuFor?.el}
        onClose={() => setMenuFor(null)}
      >
        <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>Mover a sprint</MenuItem>
        {sprints.map((s) => (
          <MenuItem
            key={s.id}
            onClick={() => {
              const t = menuFor?.ticket;
              setMenuFor(null);
              if (t) ticketsApi.update(t.id, { sprint_id: s.id }).then(onMoved).catch(onError);
            }}
          >
            {s.nombre} ({SPRINT_LABEL[s.estado] || s.estado})
          </MenuItem>
        ))}
      </Menu>
    </Paper>
  );
}

// ─────────────────────────── detalle ───────────────────────────

function CatalogField({ label, value, options, disabled, free, onChange }: {
  label: string;
  value: string | null | undefined;
  options: string[];
  disabled: boolean;
  free?: boolean;
  onChange: (v: string | null) => void;
}) {
  if (!options.length && !free) return null;
  if (!options.length) {
    return (
      <TextField
        size="small" label={label} defaultValue={value || ''} disabled={disabled}
        onBlur={(e) => { const v = e.target.value.trim() || null; if (v !== (value || null)) onChange(v); }}
      />
    );
  }
  return (
    <TextField
      select size="small" label={label} value={value || ''} disabled={disabled}
      onChange={(e) => onChange(e.target.value || null)}
    >
      <MenuItem value="">—</MenuItem>
      {options.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
    </TextField>
  );
}

function TicketDetailDrawer({ ticket, project, destinations, canEdit, onClose, onChanged, onError, requestTransition }: {
  ticket: TicketInfo | null;
  project: TicketProject | null;
  destinations: TicketDestination[];
  canEdit: boolean;
  onClose: () => void;
  onChanged: () => void;
  onError: (e: unknown) => void;
  requestTransition: (t: TicketInfo, estado: string) => boolean;
}) {
  const [comentario, setComentario] = useState('');
  const [interna, setInterna] = useState(false);
  const [busy, setBusy] = useState(false);
  const [linkForm, setLinkForm] = useState({ destino: '', tipo: 'relacionada' });
  const [effort, setEffort] = useState({ minutos: '', nota: '' });
  const [csatScore, setCsatScore] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);

  const doAction = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try { await fn(); onChanged(); }
    catch (exc) { onError(exc); }
    finally { setBusy(false); }
  };

  if (!ticket) return null;
  const estados = project?.workflow.estados || [];
  const cats = project?.catalogos;
  const cerrado = ticket.estado_grupo === 'hecho' || ticket.estado_grupo === 'cancelado';
  const assigneeValue = ticket.asignado_tipo
    ? `${ticket.asignado_tipo}:${destinations.find((d) => d.tipo === ticket.asignado_tipo && d.nombre === ticket.asignado)?.ref || ''}`
    : 'nadie';
  const catOptions = Object.keys(cats?.categorias || {});
  const subcatOptions = (cats?.categorias || {})[ticket.categoria || ''] || [];

  const patch = (fields: Parameters<typeof ticketsApi.update>[1]) =>
    doAction(() => ticketsApi.update(ticket.id, fields));

  return (
    <Drawer
      anchor="right"
      open={!!ticket}
      onClose={onClose}
      PaperProps={{ sx: { width: { xs: '100%', sm: 640 }, p: 3 } }}
    >
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5, height: '100%', overflowY: 'auto' }}>
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
            <Typography variant="body2" sx={{ fontFamily: 'monospace' }} color="text.secondary">
              {ticket.codigo}
            </Typography>
            <TypeChip value={ticket.tipo} />
            <PriorityChip value={ticket.prioridad} />
            {ticket.canal && <Chip size="small" variant="outlined" label={ticket.canal} />}
            {!!ticket.reaperturas && (
              <Chip size="small" variant="outlined" color="warning"
                label={`${ticket.reaperturas} reapertura${ticket.reaperturas > 1 ? 's' : ''}`} />
            )}
            {ticket.origen !== 'cwp' && (
              <Chip size="small" variant="outlined" label={`importado · ${ticket.ref_externa || ''}`} />
            )}
          </Box>
          <Typography variant="h6" sx={{ mt: 1 }}>{ticket.titulo}</Typography>
          <Box sx={{ mt: 1 }}>
            <SlaBadges ticket={ticket} />
          </Box>
        </Box>

        {/* acciones rápidas */}
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField
            select size="small" label="Estado" value={ticket.estado}
            disabled={busy || !canEdit}
            onChange={(e) => {
              const destino = e.target.value;
              if (!requestTransition(ticket, destino)) {
                doAction(() => ticketsApi.transition(ticket.id, destino));
              }
            }}
          >
            {estados.map((s) => <MenuItem key={s.id} value={s.id}>{s.nombre}</MenuItem>)}
          </TextField>
          <TextField
            select size="small" label="Asignado a" value={assigneeValue}
            disabled={busy || !canEdit}
            onChange={(e) => doAction(() => ticketsApi.assign(ticket.id, e.target.value === 'nadie' ? null : e.target.value))}
          >
            <MenuItem value="nadie">Sin asignar</MenuItem>
            <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>Agentes</MenuItem>
            {destinations.filter((d) => d.tipo === 'agente').map((d) => (
              <MenuItem key={d.ref} value={`agente:${d.ref}`} sx={{ pl: 4 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}><Robot size={14} weight="bold" /> {d.nombre}</Box>
              </MenuItem>
            ))}
            <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>Personas</MenuItem>
            {destinations.filter((d) => d.tipo === 'usuario').map((d) => (
              <MenuItem key={d.ref} value={`usuario:${d.ref}`} sx={{ pl: 4 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}><User size={14} weight="bold" /> {d.nombre}</Box>
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select size="small" label="Prioridad" value={ticket.prioridad}
            disabled={busy || !canEdit}
            onChange={(e) => doAction(() => ticketsApi.update(ticket.id, { prioridad: e.target.value }))}
          >
            {Object.entries(PRIO).map(([k, v]) => <MenuItem key={k} value={k}>{v.label}</MenuItem>)}
          </TextField>
          <TextField
            size="small" label="Puntos" type="number"
            defaultValue={ticket.puntos ?? ''} disabled={!canEdit}
            inputProps={{ min: 0, step: 0.5 }}
            onBlur={(e) => {
              const v = e.target.value === '' ? null : Number(e.target.value);
              if (v !== ticket.puntos) doAction(() => ticketsApi.update(ticket.id, { puntos: v }));
            }}
          />
        </Box>

        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <Typography variant="caption" color="text.secondary">Informa: {ticket.informador || '—'}</Typography>
          <Typography variant="caption" color="text.secondary">Creado: {when(ticket.creado)}</Typography>
          <Typography variant="caption" color="text.secondary">Plazo: {when(ticket.plazo)}</Typography>
          {ticket.epica && <Typography variant="caption" color="text.secondary">Épica: {ticket.epica}</Typography>}
          {ticket.padre && <Typography variant="caption" color="text.secondary">Padre: {ticket.padre}</Typography>}
        </Box>
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <Typography variant="caption" color="text.secondary">1ª respuesta: {when(ticket.primera_respuesta)}</Typography>
          <Typography variant="caption" color="text.secondary">1ª asignación: {when(ticket.primera_asignacion)}</Typography>
          <Typography variant="caption" color="text.secondary">Resuelto: {when(ticket.resuelto)}</Typography>
          <Typography variant="caption" color="text.secondary">Cerrado: {when(ticket.cerrado)}</Typography>
          {!!ticket.pausa_seg && (
            <Typography variant="caption" color="text.secondary">Pausado: {fmtSeg(ticket.pausa_seg)}</Typography>
          )}
        </Box>

        <Divider />

        {/* clasificación estructurada */}
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1.5 }}>Clasificación</Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
            <CatalogField label="Categoría" value={ticket.categoria} options={catOptions}
              disabled={busy || !canEdit} onChange={(v) => patch({ categoria: v })} />
            <CatalogField label="Subcategoría" value={ticket.subcategoria} options={subcatOptions}
              disabled={busy || !canEdit} onChange={(v) => patch({ subcategoria: v })} />
            <CatalogField label="Servicio" value={ticket.servicio} options={cats?.servicios || []}
              disabled={busy || !canEdit} free onChange={(v) => patch({ servicio: v })} />
            <CatalogField label="Canal" value={ticket.canal} options={cats?.canales || []}
              disabled={busy || !canEdit} free onChange={(v) => patch({ canal: v })} />
            <CatalogField label="Impacto" value={ticket.impacto} options={cats?.impactos || []}
              disabled={busy || !canEdit} onChange={(v) => patch({ impacto: v })} />
            <CatalogField label="Urgencia" value={ticket.urgencia} options={cats?.urgencias || []}
              disabled={busy || !canEdit} onChange={(v) => patch({ urgencia: v })} />
            <TextField size="small" label="Cliente / sociedad" defaultValue={ticket.cliente || ''}
              disabled={!canEdit}
              onBlur={(e) => { const v = e.target.value.trim() || null; if (v !== (ticket.cliente || null)) patch({ cliente: v }); }} />
            <TextField size="small" label="Proveedor" defaultValue={ticket.proveedor || ''}
              disabled={!canEdit}
              onBlur={(e) => { const v = e.target.value.trim() || null; if (v !== (ticket.proveedor || null)) patch({ proveedor: v }); }} />
            <TextField size="small" label="Ubicación" defaultValue={ticket.ubicacion || ''}
              disabled={!canEdit}
              onBlur={(e) => { const v = e.target.value.trim() || null; if (v !== (ticket.ubicacion || null)) patch({ ubicacion: v }); }} />
            <TextField size="small" label="Centro de coste" defaultValue={ticket.centro_coste || ''}
              disabled={!canEdit}
              onBlur={(e) => { const v = e.target.value.trim() || null; if (v !== (ticket.centro_coste || null)) patch({ centro_coste: v }); }} />
          </Box>
        </Box>

        {/* resolución / cierre */}
        {(ticket.codigo_resolucion || ticket.causa_raiz || canEdit) && (
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
            <CatalogField label="Código de resolución" value={ticket.codigo_resolucion}
              options={cats?.codigos_resolucion || []} disabled={busy || !canEdit}
              onChange={(v) => patch({ codigo_resolucion: v })} />
            <CatalogField label="Causa raíz" value={ticket.causa_raiz}
              options={cats?.causas_raiz || []} disabled={busy || !canEdit} free
              onChange={(v) => patch({ causa_raiz: v })} />
          </Box>
        )}

        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>Descripción</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-wrap' }}>
            {ticket.descripcion || 'Sin descripción.'}
          </Typography>
        </Box>

        {/* vínculos */}
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
            <Typography variant="subtitle2" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
              <LinkIcon size={16} weight="bold" /> Vínculos ({ticket.vinculos?.length || 0})
            </Typography>
          </Box>
          {(ticket.vinculos || []).map((l) => (
            <Box key={l.id} sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 0.25 }}>
              <Chip size="small" variant="outlined" label={LINK_LABEL[l.tipo] || l.tipo} />
              <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>{l.ticket?.codigo || '—'}</Typography>
              <Typography variant="caption" color="text.secondary" noWrap sx={{ flex: 1 }}>
                {l.ticket?.titulo}
              </Typography>
              {canEdit && (
                <IconButton size="small" disabled={busy}
                  onClick={() => doAction(() => ticketsApi.unlink(ticket.id, l.id))}>
                  <Trash size={14} weight="bold" />
                </IconButton>
              )}
            </Box>
          ))}
          {canEdit && (
            <Box sx={{ display: 'flex', gap: 1, mt: 1 }}>
              <TextField
                select size="small" label="Tipo" value={linkForm.tipo}
                onChange={(e) => setLinkForm({ ...linkForm, tipo: e.target.value })}
                sx={{ minWidth: 150 }}
              >
                {Object.entries(LINK_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
              </TextField>
              <TextField
                size="small" label="Ticket (SOP-12)" value={linkForm.destino}
                onChange={(e) => setLinkForm({ ...linkForm, destino: e.target.value })}
                sx={{ flex: 1 }}
              />
              <Button
                variant="outlined" size="small" disabled={busy || !linkForm.destino.trim()}
                onClick={() => doAction(async () => {
                  await ticketsApi.link(ticket.id, linkForm.destino.trim(), linkForm.tipo);
                  setLinkForm({ destino: '', tipo: 'relacionada' });
                })}
              >
                Vincular
              </Button>
            </Box>
          )}
        </Box>

        {/* adjuntos */}
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
            <Typography variant="subtitle2" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
              <Paperclip size={16} weight="bold" /> Adjuntos
            </Typography>
            {canEdit && (
              <Button size="small" variant="outlined" onClick={() => fileInput.current?.click()} disabled={busy}>
                Subir
              </Button>
            )}
            <input
              ref={fileInput} type="file" hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) doAction(() => ticketsApi.uploadAttachment(ticket.id, f));
                e.target.value = '';
              }}
            />
          </Box>
          {(ticket.adjuntos_detalle || []).map((a) => (
            <Box key={a.id} component="a" href={ticketsApi.attachmentUrl(a.id)}
              sx={{ display: 'flex', alignItems: 'center', gap: 1, color: 'primary.main', textDecoration: 'none', '&:hover': { textDecoration: 'underline' } }}>
              <Paperclip size={14} weight="bold" />
              <Typography variant="body2">{a.nombre}</Typography>
              <Typography variant="caption" color="text.secondary">
                ({Math.round(a.bytes / 1024)} KB · {a.autor})
              </Typography>
            </Box>
          ))}
        </Box>

        {/* imputaciones de esfuerzo */}
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1, display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <Clock size={16} weight="bold" /> Esfuerzo imputado (
            {fmtMin((ticket.imputaciones || []).reduce((a, e) => a + e.minutos, 0))})
          </Typography>
          {(ticket.imputaciones || []).map((e) => (
            <Box key={e.id} sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 0.25 }}>
              <Typography variant="body2" sx={{ width: 70 }}>{fmtMin(e.minutos)}</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }} noWrap>
                {e.nota || '—'} · {e.actor}{e.centro_coste ? ` · ${e.centro_coste}` : ''}
              </Typography>
              {canEdit && (
                <IconButton size="small" disabled={busy}
                  onClick={() => doAction(() => ticketsApi.deleteTimeEntry(ticket.id, e.id))}>
                  <Trash size={14} weight="bold" />
                </IconButton>
              )}
            </Box>
          ))}
          {canEdit && (
            <Box sx={{ display: 'flex', gap: 1, mt: 1 }}>
              <TextField
                size="small" label="Minutos" type="number" value={effort.minutos}
                inputProps={{ min: 1 }}
                onChange={(e) => setEffort({ ...effort, minutos: e.target.value })}
                sx={{ width: 110 }}
              />
              <TextField
                size="small" label="Nota" value={effort.nota}
                onChange={(e) => setEffort({ ...effort, nota: e.target.value })}
                sx={{ flex: 1 }}
              />
              <Button
                variant="outlined" size="small" disabled={busy || !Number(effort.minutos)}
                onClick={() => doAction(async () => {
                  await ticketsApi.addTimeEntry(ticket.id, {
                    minutos: Number(effort.minutos), nota: effort.nota || undefined,
                  });
                  setEffort({ minutos: '', nota: '' });
                })}
              >
                Imputar
              </Button>
            </Box>
          )}
        </Box>

        {/* CSAT */}
        {cerrado && (
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 1, display: 'flex', alignItems: 'center', gap: 0.5 }}>
              <Star size={16} weight="bold" /> Valoración (CSAT)
            </Typography>
            {ticket.csat ? (
              <Typography variant="body2" color="text.secondary">
                {ticket.csat.puntuacion}/5{ticket.csat.comentario ? ` — ${ticket.csat.comentario}` : ''}
                {' '}({when(ticket.csat.fecha)})
              </Typography>
            ) : canEdit ? (
              <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center' }}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <IconButton
                    key={n} size="small" disabled={busy}
                    onClick={() => { setCsatScore(n); doAction(() => ticketsApi.rateCsat(ticket.id, n)); }}
                  >
                    <Star size={20} weight={n <= csatScore ? 'fill' : 'bold'} />
                  </IconButton>
                ))}
              </Box>
            ) : (
              <Typography variant="caption" color="text.secondary">Sin valorar.</Typography>
            )}
          </Paper>
        )}

        <Divider />

        {/* comentarios */}
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1.5 }}>
            Comentarios ({ticket.comentarios_detalle?.length || 0})
          </Typography>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
            {(ticket.comentarios_detalle || []).map((c) => (
              <Box key={c.id} sx={{ display: 'flex', gap: 1.5 }}>
                <Avatar sx={{ width: 28, height: 28, bgcolor: c.tipo === 'agente' ? 'primary.main' : 'action.selected' }}>
                  {c.tipo === 'agente' ? <Robot size={14} weight="bold" /> : <User size={14} weight="bold" />}
                </Avatar>
                <Box>
                  <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1 }}>
                    <Typography variant="body2" fontWeight={600}>{c.autor}</Typography>
                    <Typography variant="caption" color="text.secondary">{when(c.fecha)}</Typography>
                    {c.interna && <Chip size="small" variant="outlined" label="interna" sx={{ height: 18 }} />}
                  </Box>
                  <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-wrap' }}>{c.texto}</Typography>
                </Box>
              </Box>
            ))}
          </Box>
          <Box sx={{ mt: 2, display: 'flex', gap: 1, alignItems: 'flex-start' }}>
            <Box sx={{ flex: 1 }}>
              <TextField
                size="small" fullWidth multiline minRows={2}
                placeholder="Escribe un comentario…"
                value={comentario} onChange={(e) => setComentario(e.target.value)}
              />
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 0.5 }}>
                <Switch size="small" checked={interna} onChange={(e) => setInterna(e.target.checked)} />
                <Typography variant="caption" color="text.secondary">
                  Nota interna (no cuenta como respuesta pública / FRT)
                </Typography>
              </Box>
            </Box>
            <Button
              variant="contained"
              disabled={busy || !comentario.trim()}
              onClick={() => doAction(async () => {
                await ticketsApi.comment(ticket.id, comentario.trim(), interna);
                setComentario('');
                setInterna(false);
              })}
            >
              Enviar
            </Button>
          </Box>
        </Box>

        <Divider />

        {/* historial */}
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1.5, display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <Clock size={16} weight="bold" /> Historial
          </Typography>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
            {(ticket.historial || []).map((e) => (
              <Box key={e.id} sx={{ display: 'flex', gap: 1.5, alignItems: 'baseline' }}>
                <Typography variant="caption" color="text.secondary" sx={{ width: 110, flexShrink: 0 }}>
                  {when(e.fecha)}
                </Typography>
                <Typography variant="caption" color="text.secondary" sx={{ width: 130, flexShrink: 0 }}>
                  {e.actor_tipo === 'agente' ? '🤖' : e.actor_tipo === 'persona' ? '👤' : '⚙️'} {e.actor}
                </Typography>
                <Typography variant="caption">
                  {e.campo ? `${e.campo}: ${e.antes || '—'} → ${e.despues || '—'}` : e.texto || e.tipo}
                </Typography>
              </Box>
            ))}
          </Box>
        </Box>
      </Box>
    </Drawer>
  );
}

// ─────────────────────────── diálogo de transición gobernada ───────────────────────────

function TransitionDialog({ pending, project, onClose, onDone, onError }: {
  pending: { ticket: TicketInfo; estado: string; grupo: string } | null;
  project: TicketProject | null;
  onClose: () => void;
  onDone: () => void;
  onError: (e: unknown) => void;
}) {
  const [resolucion, setResolucion] = useState('');
  const [causa, setCausa] = useState('');
  const [motivo, setMotivo] = useState('');
  const [modo, setModo] = useState('continuar');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setResolucion(''); setCausa(''); setMotivo(''); setModo('continuar');
  }, [pending?.ticket.id, pending?.estado]);

  if (!pending) return null;
  const { ticket, estado, grupo } = pending;
  const cats = project?.catalogos;
  const cerrado = ticket.estado_grupo === 'hecho' || ticket.estado_grupo === 'cancelado';
  const esReapertura = cerrado && (grupo === 'abierto' || grupo === 'pausa');
  const esResolucion = grupo === 'hecho' && !cerrado;
  const nombreEstado = project?.workflow.estados.find((s) => s.id === estado)?.nombre || estado;
  const ventana = project?.ventana_reapertura_dias ?? 30;
  const refCierre = ticket.cerrado || ticket.resuelto;
  const fueraVentana = esReapertura && refCierre
    && (Date.now() - new Date(refCierre).getTime()) > ventana * 86400000;

  const submit = async () => {
    setBusy(true);
    try {
      await ticketsApi.transition(ticket.id, estado, {
        resolucion: resolucion || undefined,
        causa: causa || undefined,
        motivo: motivo || undefined,
        modo: esReapertura ? modo : undefined,
      });
      onDone();
    } catch (exc) { onError(exc); }
    finally { setBusy(false); }
  };

  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>
        {esReapertura ? 'Reabrir' : 'Resolver'} {ticket.codigo} → {nombreEstado}
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        {esResolucion && (
          <>
            <Alert severity="info">
              Resolver exige un código de resolución catalogado — evita «cierres sucios» y alimenta los informes.
            </Alert>
            <TextField
              select size="small" label="Código de resolución" required value={resolucion}
              onChange={(e) => setResolucion(e.target.value)}
            >
              {(cats?.codigos_resolucion || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
            </TextField>
            <TextField
              select size="small" label="Causa raíz (opcional)" value={causa}
              onChange={(e) => setCausa(e.target.value)}
            >
              <MenuItem value="">—</MenuItem>
              {(cats?.causas_raiz || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
            </TextField>
          </>
        )}
        {esReapertura && (
          <>
            {fueraVentana ? (
              <Alert severity="warning">
                Fuera de la ventana de reapertura ({ventana} días desde {when(refCierre)}).
                Crea un ticket nuevo vinculado como recurrencia desde el detalle.
              </Alert>
            ) : (
              <>
                <Alert severity="warning">
                  Reabrir exige un motivo catalogado. El reloj de resolución puede continuar o reiniciarse.
                </Alert>
                <TextField
                  select size="small" label="Motivo de reapertura" required value={motivo}
                  onChange={(e) => setMotivo(e.target.value)}
                >
                  {(cats?.motivos_reapertura || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
                </TextField>
                <TextField
                  select size="small" label="Reloj de resolución" value={modo}
                  onChange={(e) => setModo(e.target.value)}
                >
                  <MenuItem value="continuar">Continuar (TTR acumulado)</MenuItem>
                  <MenuItem value="reiniciar">Reiniciar (nuevo ciclo)</MenuItem>
                </TextField>
              </>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button
          variant="contained"
          disabled={busy || fueraVentana || (esResolucion && !resolucion) || (esReapertura && !motivo)}
          onClick={submit}
        >
          {esReapertura ? 'Reabrir' : 'Resolver'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── diálogos ───────────────────────────

function DestinationMenuItems({ destinations }: { destinations: TicketDestination[] }) {
  return (
    <>
      <MenuItem value="nadie">Sin asignar</MenuItem>
      <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>Agentes</MenuItem>
      {destinations.filter((d) => d.tipo === 'agente').map((d) => (
        <MenuItem key={d.ref} value={`agente:${d.ref}`} sx={{ pl: 4 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}><Robot size={14} weight="bold" /> {d.nombre}</Box>
        </MenuItem>
      ))}
      <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>Personas</MenuItem>
      {destinations.filter((d) => d.tipo === 'usuario').map((d) => (
        <MenuItem key={d.ref} value={`usuario:${d.ref}`} sx={{ pl: 4 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}><User size={14} weight="bold" /> {d.nombre}</Box>
        </MenuItem>
      ))}
    </>
  );
}

function CreateTicketDialog({ open, onClose, projects, projectKey, destinations, onCreated, onError }: {
  open: boolean;
  onClose: () => void;
  projects: TicketProject[];
  projectKey: string;
  destinations: TicketDestination[];
  onCreated: (t: TicketInfo) => void;
  onError: (e: unknown) => void;
}) {
  const [form, setForm] = useState({
    proyecto: projectKey, titulo: '', descripcion: '', tipo: 'tarea', prioridad: 'normal', asignado: 'nadie',
    categoria: '', subcategoria: '', servicio: '', canal: 'consola', impacto: '', urgencia: '',
    cliente: '', proveedor: '', centro_coste: '',
  });
  const [busy, setBusy] = useState(false);
  useEffect(() => setForm((f) => ({ ...f, proyecto: projectKey })), [projectKey]);
  const formProject = projects.find((p) => p.clave === form.proyecto);
  const formCats = formProject?.catalogos;
  const catOptions = Object.keys(formCats?.categorias || {});
  const subcatOptions = (formCats?.categorias || {})[form.categoria] || [];

  const submit = async () => {
    setBusy(true);
    try {
      const t = await ticketsApi.create({
        proyecto: form.proyecto, titulo: form.titulo.trim(), descripcion: form.descripcion || undefined,
        tipo: form.tipo, prioridad: form.prioridad,
        asignado: form.asignado === 'nadie' ? undefined : form.asignado,
        categoria: form.categoria || undefined, subcategoria: form.subcategoria || undefined,
        servicio: form.servicio || undefined, canal: form.canal || undefined,
        impacto: form.impacto || undefined, urgencia: form.urgencia || undefined,
        cliente: form.cliente || undefined, proveedor: form.proveedor || undefined,
        centro_coste: form.centro_coste || undefined,
      });
      setForm((f) => ({ ...f, titulo: '', descripcion: '' }));
      onCreated(t);
    } catch (exc) { onError(exc); setBusy(false); }
  };

  return (
    <Dialog open={open} onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nuevo ticket</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField
            select size="small" label="Proyecto" value={form.proyecto}
            onChange={(e) => setForm({ ...form, proyecto: e.target.value })}
          >
            {projects.map((p) => <MenuItem key={p.id} value={p.clave}>{p.clave} · {p.nombre}</MenuItem>)}
          </TextField>
          <TextField
            select size="small" label="Tipo" value={form.tipo}
            onChange={(e) => setForm({ ...form, tipo: e.target.value })}
          >
            {Object.entries(TYPE_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
          </TextField>
        </Box>
        <TextField
          size="small" label="Título" value={form.titulo}
          onChange={(e) => setForm({ ...form, titulo: e.target.value })}
          placeholder="Resumen del trabajo o la incidencia"
        />
        <TextField
          size="small" label="Descripción" value={form.descripcion} multiline minRows={3}
          onChange={(e) => setForm({ ...form, descripcion: e.target.value })}
          placeholder="Contexto, pasos para reproducir, criterios de aceptación…"
        />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField
            select size="small" label="Prioridad" value={form.prioridad}
            onChange={(e) => setForm({ ...form, prioridad: e.target.value })}
          >
            {Object.entries(PRIO).map(([k, v]) => <MenuItem key={k} value={k}>{v.label}</MenuItem>)}
          </TextField>
          <TextField
            select size="small" label="Asignar a" value={form.asignado}
            onChange={(e) => setForm({ ...form, asignado: e.target.value })}
          >
            <DestinationMenuItems destinations={destinations} />
          </TextField>
        </Box>
        <Divider />
        <Typography variant="caption" fontWeight={600} color="text.secondary">Clasificación</Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField
            select size="small" label="Categoría" value={form.categoria}
            onChange={(e) => setForm({ ...form, categoria: e.target.value, subcategoria: '' })}
          >
            <MenuItem value="">—</MenuItem>
            {catOptions.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </TextField>
          <TextField
            select size="small" label="Subcategoría" value={form.subcategoria}
            disabled={!subcatOptions.length}
            onChange={(e) => setForm({ ...form, subcategoria: e.target.value })}
          >
            <MenuItem value="">—</MenuItem>
            {subcatOptions.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </TextField>
          {(formCats?.servicios?.length ? (
            <TextField
              select size="small" label="Servicio" value={form.servicio}
              onChange={(e) => setForm({ ...form, servicio: e.target.value })}
            >
              <MenuItem value="">—</MenuItem>
              {formCats.servicios.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
            </TextField>
          ) : (
            <TextField size="small" label="Servicio" value={form.servicio}
              onChange={(e) => setForm({ ...form, servicio: e.target.value })} />
          ))}
          <TextField
            select size="small" label="Canal" value={form.canal}
            onChange={(e) => setForm({ ...form, canal: e.target.value })}
          >
            {(formCats?.canales || ['consola', 'correo', 'telefono', 'monitorizacion', 'agente', 'api']).map((o) => (
              <MenuItem key={o} value={o}>{o}</MenuItem>
            ))}
          </TextField>
          <TextField
            select size="small" label="Impacto" value={form.impacto}
            onChange={(e) => setForm({ ...form, impacto: e.target.value })}
          >
            <MenuItem value="">—</MenuItem>
            {(formCats?.impactos || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </TextField>
          <TextField
            select size="small" label="Urgencia" value={form.urgencia}
            onChange={(e) => setForm({ ...form, urgencia: e.target.value })}
          >
            <MenuItem value="">—</MenuItem>
            {(formCats?.urgencias || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </TextField>
          <TextField size="small" label="Cliente / sociedad" value={form.cliente}
            onChange={(e) => setForm({ ...form, cliente: e.target.value })} />
          <TextField size="small" label="Proveedor" value={form.proveedor}
            onChange={(e) => setForm({ ...form, proveedor: e.target.value })} />
          <TextField size="small" label="Centro de coste" value={form.centro_coste}
            onChange={(e) => setForm({ ...form, centro_coste: e.target.value })} />
        </Box>
        <Typography variant="caption" color="text.secondary">
          Si lo asignas a un agente, recibirá el encargo en su bus y arrancará un turno de trabajo.
        </Typography>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button variant="contained" onClick={submit} disabled={busy || form.titulo.trim().length < 3 || !form.proyecto}>
          Crear ticket
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function NewProjectDialog({ open, onClose, onCreated }: {
  open: boolean;
  onClose: () => void;
  onCreated: (p: TicketProject) => void;
}) {
  const [form, setForm] = useState({ clave: '', nombre: '', descripcion: '' });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  return (
    <Dialog open={open} onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nuevo proyecto de tickets</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        {err && <Alert severity="error">{err}</Alert>}
        <TextField
          size="small" label="Clave" value={form.clave} placeholder="SOP"
          inputProps={{ maxLength: 8 }}
          onChange={(e) => setForm({ ...form, clave: e.target.value.toUpperCase() })}
          helperText="Prefija los códigos de los tickets (SOP-1, SOP-2…)"
        />
        <TextField
          size="small" label="Nombre" value={form.nombre} placeholder="Soporte al cliente"
          onChange={(e) => setForm({ ...form, nombre: e.target.value })}
        />
        <TextField
          size="small" label="Descripción" value={form.descripcion} multiline minRows={2}
          onChange={(e) => setForm({ ...form, descripcion: e.target.value })}
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button
          variant="contained"
          disabled={busy || form.clave.length < 2 || form.nombre.length < 2}
          onClick={async () => {
            setBusy(true);
            try {
              const p = await ticketsApi.createProject(form);
              setErr(''); onCreated(p); onClose();
            } catch (exc) { setErr(errorMessage(exc)); }
            finally { setBusy(false); }
          }}
        >
          Crear
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SprintDialog({ open, onClose, project, onDone, onError }: {
  open: boolean;
  onClose: () => void;
  project: TicketProject | null;
  onDone: () => void;
  onError: (e: unknown) => void;
}) {
  const [form, setForm] = useState({ nombre: '', objetivo: '' });
  const [busy, setBusy] = useState(false);
  if (!project) return null;
  return (
    <Dialog open={open} onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nuevo sprint · {project.clave}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <TextField
          size="small" label="Nombre" value={form.nombre} placeholder="Sprint 12"
          onChange={(e) => setForm({ ...form, nombre: e.target.value })}
        />
        <TextField
          size="small" label="Objetivo" value={form.objetivo} multiline minRows={2}
          onChange={(e) => setForm({ ...form, objetivo: e.target.value })}
        />
        <Typography variant="caption" color="text.secondary">
          El sprint se crea en estado «futuro»; arráncalo desde Backlog y sprints.
        </Typography>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button
          variant="contained"
          disabled={busy || !form.nombre.trim()}
          onClick={async () => {
            setBusy(true);
            try {
              await ticketsApi.createSprint(project.clave, form);
              onClose(); onDone();
            } catch (exc) { onError(exc); }
            finally { setBusy(false); }
          }}
        >
          Crear sprint
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── automatismos ───────────────────────────

type CondRow = { campo: string; op: string; valor: string };
type ActRow = Record<string, string>;

function condToRow(c: Record<string, unknown>): CondRow {
  const valor = c.valor ?? c.es;
  return {
    campo: String(c.campo || 'prioridad'),
    op: String(c.op || 'es'),
    valor: Array.isArray(valor) ? valor.join(', ') : String(valor ?? ''),
  };
}

function rowToCond(r: CondRow): Record<string, unknown> {
  const out: Record<string, unknown> = { campo: r.campo, op: r.op };
  if (r.op === 'en') {
    out.valor = r.valor.split(',').map((s) => s.trim()).filter(Boolean);
  } else if (r.op !== 'vacio' && r.op !== 'no_vacio') {
    const n = Number(r.valor);
    out.valor = r.valor !== '' && !Number.isNaN(n) ? n : r.valor;
  }
  return out;
}

const ACTION_PARAMS: Record<string, { key: string; label: string; ph: string }[]> = {
  asignar: [{ key: 'grupo', label: 'Equipo', ph: 'nombre del equipo' },
            { key: 'estrategia', label: 'Estrategia (opc.)', ph: 'round_robin' }],
  asignar_agente: [{ key: 'slug', label: 'Agente', ph: 'slug del agente' }],
  editar_campo: [{ key: 'campo', label: 'Campo', ph: 'prioridad' },
                 { key: 'valor', label: 'Valor', ph: 'alta' }],
  escalar: [{ key: 'a', label: 'A', ph: 'lead | email' },
            { key: 'mensaje', label: 'Mensaje', ph: 'requiere atención' }],
  transicionar: [{ key: 'estado', label: 'Estado destino', ph: 'en_curso' }],
  etiquetar: [{ key: 'etiqueta', label: 'Etiqueta', ph: 'escalado' }],
  comentar: [{ key: 'texto', label: 'Texto', ph: 'Comentario automático' },
             { key: 'interna', label: 'Interna (si/no)', ph: 'si' }],
  notificar_usuario: [{ key: 'a', label: 'Destinatario', ph: 'lead | email' },
                      { key: 'mensaje', label: 'Mensaje', ph: 'aviso' }],
  enviar_bus: [{ key: 'destino', label: 'Destino', ph: 'slug del agente' },
               { key: 'mensaje', label: 'Mensaje', ph: 'revisa el ticket' }],
  vincular: [{ key: 'destino', label: 'Ticket destino', ph: 'OPS-12' },
             { key: 'tipo_vinculo', label: 'Tipo', ph: 'relacionada' }],
  crear_subtarea: [{ key: 'titulo', label: 'Título', ph: 'Subtarea' },
                   { key: 'tipo_ticket', label: 'Tipo', ph: 'tarea' }],
};

const noValueOps = new Set(['vacio', 'no_vacio']);

function describeCond(c: Record<string, unknown>): string {
  const campo = COND_FIELDS[String(c.campo)] || String(c.campo);
  const op = COND_OPS[String(c.op || 'es')] || String(c.op || 'es');
  const valor = c.valor ?? c.es;
  const v = Array.isArray(valor) ? valor.join(', ') : String(valor ?? '');
  return `${campo} ${op}${v ? ` ${v}` : ''}`;
}

function describeAct(a: Record<string, unknown>): string {
  const tipo = ACTION_TYPES[String(a.tipo)] || String(a.tipo);
  const det = Object.entries(a)
    .filter(([k, v]) => k !== 'tipo' && v !== '' && v != null)
    .map(([k, v]) => `${k}=${v}`).join(' ');
  return det ? `${tipo} (${det})` : tipo;
}

function AutomationsPanel({ project, canEdit, onChanged, onError, onNotice }: {
  project: TicketProject;
  canEdit: boolean;
  onChanged: () => void;
  onError: (e: unknown) => void;
  onNotice: (m: string) => void;
}) {
  const [section, setSection] = useState<'reglas' | 'equipos' | 'colas'>('reglas');
  const [groups, setGroups] = useState<TicketGroup[]>([]);
  const [queues, setQueues] = useState<TicketQueue[]>([]);
  const [open, setOpen] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [formErr, setFormErr] = useState('');
  const [form, setForm] = useState<{
    nombre: string; trigger: string; match: 'todas' | 'cualquiera';
    cada_min: string; condiciones: CondRow[]; acciones: ActRow[];
  }>({ nombre: '', trigger: 'al_crear', match: 'todas', cada_min: '',
      condiciones: [], acciones: [{ tipo: 'comentar' }] });

  const loadExtra = useCallback(() => {
    ticketsApi.groups(project.clave).then(setGroups).catch(() => {});
    ticketsApi.queues(project.clave).then(setQueues).catch(() => {});
  }, [project.clave]);
  useEffect(loadExtra, [loadExtra]);

  const blankForm = {
    nombre: '', trigger: 'al_crear', match: 'todas' as const, cada_min: '',
    condiciones: [] as CondRow[], acciones: [{ tipo: 'comentar' }] as ActRow[],
  };

  const openNew = () => { setEditId(null); setForm(blankForm); setFormErr(''); setOpen(true); };
  const openEdit = (r: TicketProject['automatismos'][0]) => {
    setEditId(r.id);
    setForm({
      nombre: r.nombre, trigger: r.trigger, match: r.match || 'todas',
      cada_min: r.cada_min ? String(r.cada_min) : '',
      condiciones: (r.condiciones || []).map(condToRow),
      acciones: (r.acciones || []).map((a) => Object.fromEntries(
        Object.entries(a).map(([k, v]) => [k, String(v ?? '')]))),
    });
    setFormErr('');
    setOpen(true);
  };

  const save = async () => {
    setBusy(true);
    setFormErr('');
    try {
      const payload = {
        nombre: form.nombre.trim(), trigger: form.trigger, match: form.match,
        cada_min: form.cada_min ? Number(form.cada_min) : null,
        condiciones: form.condiciones.map(rowToCond),
        acciones: form.acciones.map((a) => Object.fromEntries(
          Object.entries(a).filter(([, v]) => v !== ''))),
      };
      if (editId) await ticketsApi.updateAutomation(editId, payload);
      else await ticketsApi.createAutomation(project.clave, payload);
      setOpen(false);
      onChanged();
      onNotice(editId ? 'Regla actualizada' : 'Regla creada');
    } catch (exc) {
      setFormErr(errorMessage(exc));
    } finally { setBusy(false); }
  };

  const setCond = (i: number, patch: Partial<CondRow>) =>
    setForm((f) => ({ ...f, condiciones: f.condiciones.map((c, j) => (j === i ? { ...c, ...patch } : c)) }));
  const setAct = (i: number, patch: ActRow) =>
    setForm((f) => ({ ...f, acciones: f.acciones.map((a, j) => (j === i ? { ...a, ...patch } : a)) }));

  return (
    <Box>
      <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 720, mb: 2 }}>
        Motor de automatización estilo JSM: reglas «cuando pase X → hacer Y», equipos de
        asignación con estrategias (turno rotativo, menos cargado, por habilidad…) y colas
        de trabajo guardadas.
      </Typography>
      <Tabs value={section} onChange={(_, v) => setSection(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="reglas" label={`Reglas (${project.automatismos.length})`} />
        <Tab value="equipos" label={`Equipos (${groups.length})`} />
        <Tab value="colas" label={`Colas (${queues.length})`} />
      </Tabs>

      {section === 'reglas' && (
        <Box>
          <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1 }}>
            {canEdit && (
              <Button variant="contained" size="small" startIcon={<Plus size={16} weight="bold" />} onClick={openNew}>
                Nueva regla
              </Button>
            )}
          </Box>
          {!project.automatismos.length ? (
            <Alert severity="info">
              Sin reglas todavía. Ejemplo: «al crear, si prioridad=crítica → asignar al equipo de soporte».
            </Alert>
          ) : (
            project.automatismos.map((r) => (
              <Paper
                key={r.id}
                variant="outlined"
                sx={{ display: 'flex', alignItems: 'center', gap: 2, px: 2, py: 1.5, mb: 1 }}
              >
                <Switch
                  size="small"
                  checked={r.activa}
                  disabled={!canEdit}
                  onChange={() => ticketsApi.toggleAutomation(r.id).then(onChanged).catch(onError)}
                />
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography variant="body2" fontWeight={600}>{r.nombre}</Typography>
                  <Typography variant="caption" color="text.secondary" component="div">
                    {TRIGGERS[r.trigger] || r.trigger}
                    {r.trigger === 'programado' && r.cada_min ? ` · cada ${r.cada_min} min` : ''}
                    {r.condiciones.length
                      ? ` · si ${r.match === 'cualquiera' ? 'cualquiera de' : 'todas'}: `
                        + r.condiciones.map(describeCond).join(r.match === 'cualquiera' ? ' o ' : ' y ')
                      : ''}
                    {` → ${r.acciones.map(describeAct).join(', ')}`}
                  </Typography>
                </Box>
                <Chip size="small" color={r.activa ? 'success' : 'default'} label={r.activa ? 'Activa' : 'Pausada'} />
                {canEdit && (
                  <>
                    <Tooltip title="Editar regla">
                      <IconButton size="small" onClick={() => openEdit(r)}>
                        <DotsThree size={18} weight="bold" />
                      </IconButton>
                    </Tooltip>
                    <Tooltip title="Eliminar regla">
                      <IconButton
                        size="small"
                        onClick={() => ticketsApi.deleteAutomation(r.id).then(onChanged).catch(onError)}
                      >
                        <Trash size={16} weight="bold" />
                      </IconButton>
                    </Tooltip>
                  </>
                )}
              </Paper>
            ))
          )}
        </Box>
      )}

      {section === 'equipos' && (
        <GroupsSection
          project={project} groups={groups} canEdit={canEdit}
          onChanged={loadExtra} onError={onError} onNotice={onNotice}
        />
      )}

      {section === 'colas' && (
        <QueuesSection
          project={project} queues={queues} canEdit={canEdit}
          onChanged={loadExtra} onError={onError} onNotice={onNotice}
        />
      )}

      <Dialog open={open} onClose={() => !busy && setOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>{editId ? 'Editar' : 'Nueva'} regla de automatismo · {project.clave}</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          {formErr && <Alert severity="error">{formErr}</Alert>}
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField
              size="small" label="Nombre" value={form.nombre} sx={{ flex: 1, minWidth: 240 }}
              onChange={(e) => setForm({ ...form, nombre: e.target.value })}
              placeholder="Escalar críticas a soporte"
            />
            <TextField
              select size="small" label="Cuándo" value={form.trigger} sx={{ minWidth: 220 }}
              onChange={(e) => setForm({ ...form, trigger: e.target.value })}
            >
              {Object.entries(TRIGGERS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
            {form.trigger === 'programado' && (
              <TextField
                size="small" label="Cada (min, ≥5)" type="number" value={form.cada_min}
                onChange={(e) => setForm({ ...form, cada_min: e.target.value })}
                sx={{ width: 140 }}
              />
            )}
          </Box>

          <Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
              <Typography variant="caption" fontWeight={600}>Condiciones</Typography>
              {form.condiciones.length > 1 && (
                <TextField
                  select size="small" value={form.match} sx={{ width: 140 }}
                  onChange={(e) => setForm({ ...form, match: e.target.value as 'todas' | 'cualquiera' })}
                >
                  <MenuItem value="todas">todas (AND)</MenuItem>
                  <MenuItem value="cualquiera">cualquiera (OR)</MenuItem>
                </TextField>
              )}
              <Button
                size="small"
                onClick={() => setForm({ ...form, condiciones: [...form.condiciones, { campo: 'prioridad', op: 'es', valor: '' }] })}
              >
                + Añadir
              </Button>
            </Box>
            {form.condiciones.map((c, i) => (
              <Box key={i} sx={{ display: 'flex', gap: 1, mb: 1, alignItems: 'center' }}>
                <TextField select size="small" value={c.campo} sx={{ minWidth: 180 }}
                  onChange={(e) => setCond(i, { campo: e.target.value })}>
                  {Object.entries(COND_FIELDS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
                </TextField>
                <TextField select size="small" value={c.op} sx={{ minWidth: 130 }}
                  onChange={(e) => setCond(i, { op: e.target.value })}>
                  {Object.entries(COND_OPS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
                </TextField>
                {!noValueOps.has(c.op) && (
                  <TextField
                    size="small" label="Valor" value={c.valor} sx={{ flex: 1 }}
                    onChange={(e) => setCond(i, { valor: e.target.value })}
                  />
                )}
                <IconButton size="small" onClick={() => setForm({
                  ...form, condiciones: form.condiciones.filter((_, j) => j !== i),
                })}>
                  <Trash size={15} weight="bold" />
                </IconButton>
              </Box>
            ))}
          </Box>

          <Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
              <Typography variant="caption" fontWeight={600}>Acciones</Typography>
              <Button
                size="small"
                onClick={() => setForm({ ...form, acciones: [...form.acciones, { tipo: 'comentar' }] })}
              >
                + Añadir
              </Button>
            </Box>
            {form.acciones.map((a, i) => (
              <Box key={i} sx={{ display: 'flex', gap: 1, mb: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                <TextField select size="small" value={a.tipo || 'comentar'} sx={{ minWidth: 180 }}
                  onChange={(e) => setAct(i, { tipo: e.target.value })}>
                  {Object.entries(ACTION_TYPES).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
                </TextField>
                {(ACTION_PARAMS[a.tipo || ''] || []).map((p) => (
                  <TextField
                    key={p.key} size="small" label={p.label} placeholder={p.ph}
                    value={a[p.key] || ''} sx={{ minWidth: 160, flex: 1 }}
                    onChange={(e) => setAct(i, { [p.key]: e.target.value })}
                  />
                ))}
                <IconButton size="small" onClick={() => setForm({
                  ...form, acciones: form.acciones.filter((_, j) => j !== i),
                })}>
                  <Trash size={15} weight="bold" />
                </IconButton>
              </Box>
            ))}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} disabled={busy}>Cancelar</Button>
          <Button variant="contained" onClick={save} disabled={busy || !form.nombre.trim()}>
            {editId ? 'Guardar' : 'Crear regla'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function GroupsSection({ project, groups, canEdit, onChanged, onError, onNotice }: {
  project: TicketProject; groups: TicketGroup[]; canEdit: boolean;
  onChanged: () => void; onError: (e: unknown) => void; onNotice: (m: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [formErr, setFormErr] = useState('');
  const [form, setForm] = useState<{ nombre: string; estrategia: string; miembros: ActRow[] }>({
    nombre: '', estrategia: 'round_robin', miembros: [],
  });

  const openNew = () => {
    setEditId(null);
    setForm({ nombre: '', estrategia: 'round_robin', miembros: [] });
    setFormErr('');
    setOpen(true);
  };
  const openEdit = (g: TicketGroup) => {
    setEditId(g.id);
    setForm({
      nombre: g.nombre, estrategia: g.estrategia,
      miembros: g.miembros.map((m) => ({
        tipo: m.tipo, ref: m.ref, nombre: m.nombre,
        skills: (m.skills || []).join(', '),
        max_abiertos: m.max_abiertos != null ? String(m.max_abiertos) : '',
      })),
    });
    setFormErr('');
    setOpen(true);
  };

  const save = async () => {
    setBusy(true);
    setFormErr('');
    try {
      const miembros = form.miembros.map((m) => ({
        tipo: m.tipo || 'usuario', ref: m.ref || '',
        nombre: m.nombre || undefined,
        skills: (m.skills || '').split(',').map((s) => s.trim()).filter(Boolean),
        max_abiertos: m.max_abiertos ? Number(m.max_abiertos) : null,
      })).filter((m) => m.ref);
      const payload = { nombre: form.nombre.trim(), estrategia: form.estrategia, miembros };
      if (editId) await ticketsApi.updateGroup(editId, payload);
      else await ticketsApi.createGroup(project.clave, payload);
      setOpen(false);
      onChanged();
      onNotice(editId ? 'Equipo actualizado' : 'Equipo creado');
    } catch (exc) {
      setFormErr(errorMessage(exc));
    } finally { setBusy(false); }
  };

  const setMember = (i: number, patch: ActRow) =>
    setForm((f) => ({ ...f, miembros: f.miembros.map((m, j) => (j === i ? { ...m, ...patch } : m)) }));

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 2, mb: 1 }}>
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 620 }}>
          Equipos a los que las reglas «asignar a equipo» reparten tickets según la estrategia.
        </Typography>
        {canEdit && (
          <Button variant="contained" size="small" startIcon={<Plus size={16} weight="bold" />} onClick={openNew}>
            Nuevo equipo
          </Button>
        )}
      </Box>
      {!groups.length ? (
        <Alert severity="info">Sin equipos. Crea uno para reparto automático (turno rotativo, menos cargado…).</Alert>
      ) : groups.map((g) => (
        <Paper key={g.id} variant="outlined"
          sx={{ display: 'flex', alignItems: 'center', gap: 2, px: 2, py: 1.5, mb: 1 }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="body2" fontWeight={600}>{g.nombre}</Typography>
            <Typography variant="caption" color="text.secondary">
              {ASSIGN_STRATEGIES[g.estrategia] || g.estrategia} ·{' '}
              {g.miembros.map((m) => `${m.nombre}${m.tipo === 'agente' ? ' (agente)' : ''}`).join(', ') || 'sin miembros'}
            </Typography>
          </Box>
          <Chip size="small" label={`${g.miembros.length} miembros`} />
          {canEdit && (
            <>
              <Tooltip title="Editar equipo">
                <IconButton size="small" onClick={() => openEdit(g)}>
                  <DotsThree size={18} weight="bold" />
                </IconButton>
              </Tooltip>
              <Tooltip title="Eliminar equipo">
                <IconButton size="small"
                  onClick={() => ticketsApi.deleteGroup(g.id).then(onChanged).catch(onError)}>
                  <Trash size={16} weight="bold" />
                </IconButton>
              </Tooltip>
            </>
          )}
        </Paper>
      ))}

      <Dialog open={open} onClose={() => !busy && setOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>{editId ? 'Editar' : 'Nuevo'} equipo de asignación · {project.clave}</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          {formErr && <Alert severity="error">{formErr}</Alert>}
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField
              size="small" label="Nombre" value={form.nombre} sx={{ flex: 1, minWidth: 240 }}
              onChange={(e) => setForm({ ...form, nombre: e.target.value })}
            />
            <TextField
              select size="small" label="Estrategia" value={form.estrategia} sx={{ minWidth: 200 }}
              onChange={(e) => setForm({ ...form, estrategia: e.target.value })}
            >
              {Object.entries(ASSIGN_STRATEGIES).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
          </Box>
          <Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
              <Typography variant="caption" fontWeight={600}>Miembros</Typography>
              <Button size="small" onClick={() => setForm({
                ...form, miembros: [...form.miembros, { tipo: 'usuario', ref: '', skills: '', max_abiertos: '' }],
              })}>
                + Añadir
              </Button>
            </Box>
            {form.miembros.map((m, i) => (
              <Box key={i} sx={{ display: 'flex', gap: 1, mb: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                <TextField select size="small" value={m.tipo || 'usuario'} sx={{ width: 120 }}
                  onChange={(e) => setMember(i, { tipo: e.target.value })}>
                  <MenuItem value="usuario">Persona</MenuItem>
                  <MenuItem value="agente">Agente</MenuItem>
                </TextField>
                <TextField
                  size="small" label={m.tipo === 'agente' ? 'Slug del agente' : 'Email / id'} value={m.ref || ''}
                  onChange={(e) => setMember(i, { ref: e.target.value })} sx={{ minWidth: 200, flex: 1 }}
                />
                <TextField
                  size="small" label="Skills (separadas por coma)" value={m.skills || ''}
                  onChange={(e) => setMember(i, { skills: e.target.value })} sx={{ minWidth: 180, flex: 1 }}
                />
                <TextField
                  size="small" label="Máx. abiertos" type="number" value={m.max_abiertos || ''}
                  onChange={(e) => setMember(i, { max_abiertos: e.target.value })} sx={{ width: 120 }}
                />
                <IconButton size="small" onClick={() => setForm({
                  ...form, miembros: form.miembros.filter((_, j) => j !== i),
                })}>
                  <Trash size={15} weight="bold" />
                </IconButton>
              </Box>
            ))}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} disabled={busy}>Cancelar</Button>
          <Button variant="contained" onClick={save} disabled={busy || !form.nombre.trim()}>
            {editId ? 'Guardar' : 'Crear equipo'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

const QUEUE_FILTERS: Record<string, string> = {
  estado: 'Estado', prioridad: 'Prioridad', tipo: 'Tipo', categoria: 'Categoría',
  servicio: 'Servicio', canal: 'Canal', cliente: 'Cliente', proveedor: 'Proveedor',
  impacto: 'Impacto', urgencia: 'Urgencia', asignado: 'Asignado', texto: 'Texto',
  sla: 'SLA (en_riesgo/incumplido…)', grupo_estado: 'Grupo de estado',
  scope: 'Scope (abiertos/cerrados/todos)', dias_sin_actualizar: 'Días sin tocar',
  sin_asignar: 'Sin asignar (true)', vencido: 'Vencido (true)',
};

function QueuesSection({ project, queues, canEdit, onChanged, onError, onNotice }: {
  project: TicketProject; queues: TicketQueue[]; canEdit: boolean;
  onChanged: () => void; onError: (e: unknown) => void; onNotice: (m: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [formErr, setFormErr] = useState('');
  const [form, setForm] = useState<{ nombre: string; orden: string; filtros: ActRow[] }>({
    nombre: '', orden: '0', filtros: [],
  });

  const openNew = () => {
    setEditId(null);
    setForm({ nombre: '', orden: String(queues.length), filtros: [] });
    setFormErr('');
    setOpen(true);
  };
  const openEdit = (q: TicketQueue) => {
    setEditId(q.id);
    setForm({
      nombre: q.nombre, orden: String(q.orden),
      filtros: Object.entries(q.filtros || {}).map(([clave, v]) => ({
        clave, valor: String(v ?? ''),
      })),
    });
    setFormErr('');
    setOpen(true);
  };

  const save = async () => {
    setBusy(true);
    setFormErr('');
    try {
      const filtros: Record<string, unknown> = {};
      for (const f of form.filtros) {
        if (!f.clave) continue;
        const v = f.valor || '';
        if (v === 'true' || v === 'si') filtros[f.clave] = true;
        else if (v !== '' && !Number.isNaN(Number(v)) && ['dias_sin_actualizar', 'orden'].includes(f.clave)) {
          filtros[f.clave] = Number(v);
        } else filtros[f.clave] = v;
      }
      const payload = { nombre: form.nombre.trim(), filtros, orden: Number(form.orden) || 0 };
      if (editId) await ticketsApi.updateQueue(editId, payload);
      else await ticketsApi.createQueue(project.clave, payload);
      setOpen(false);
      onChanged();
      onNotice(editId ? 'Cola actualizada' : 'Cola creada');
    } catch (exc) {
      setFormErr(errorMessage(exc));
    } finally { setBusy(false); }
  };

  const setFiltro = (i: number, patch: ActRow) =>
    setForm((f) => ({ ...f, filtros: f.filtros.map((r, j) => (j === i ? { ...r, ...patch } : r)) }));

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 2, mb: 1 }}>
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 620 }}>
          Colas guardadas de trabajo (vista de la pestaña «Lista»): triaje, SLA, pendientes…
        </Typography>
        {canEdit && (
          <Button variant="contained" size="small" startIcon={<Plus size={16} weight="bold" />} onClick={openNew}>
            Nueva cola
          </Button>
        )}
      </Box>
      {!queues.length ? (
        <Alert severity="info">Sin colas todavía.</Alert>
      ) : queues.map((q) => (
        <Paper key={q.id} variant="outlined"
          sx={{ display: 'flex', alignItems: 'center', gap: 2, px: 2, py: 1.5, mb: 1 }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="body2" fontWeight={600}>
              {q.nombre} {q.sistema && <Chip size="small" label="sistema" sx={{ ml: 1, height: 20 }} />}
            </Typography>
            <Typography variant="caption" color="text.secondary" sx={{ fontFamily: 'monospace' }}>
              {Object.entries(q.filtros || {}).map(([k, v]) => `${k}=${v}`).join(' · ') || 'sin filtros'}
            </Typography>
          </Box>
          {canEdit && (
            <>
              <Tooltip title="Editar cola">
                <IconButton size="small" onClick={() => openEdit(q)}>
                  <DotsThree size={18} weight="bold" />
                </IconButton>
              </Tooltip>
              <Tooltip title="Eliminar cola">
                <IconButton size="small"
                  onClick={() => ticketsApi.deleteQueue(q.id).then(onChanged).catch(onError)}>
                  <Trash size={16} weight="bold" />
                </IconButton>
              </Tooltip>
            </>
          )}
        </Paper>
      ))}

      <Dialog open={open} onClose={() => !busy && setOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{editId ? 'Editar' : 'Nueva'} cola · {project.clave}</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          {formErr && <Alert severity="error">{formErr}</Alert>}
          <Box sx={{ display: 'flex', gap: 2 }}>
            <TextField
              size="small" label="Nombre" value={form.nombre} sx={{ flex: 1 }}
              onChange={(e) => setForm({ ...form, nombre: e.target.value })}
            />
            <TextField
              size="small" label="Orden" type="number" value={form.orden} sx={{ width: 100 }}
              onChange={(e) => setForm({ ...form, orden: e.target.value })}
            />
          </Box>
          <Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
              <Typography variant="caption" fontWeight={600}>Filtros</Typography>
              <Button size="small" onClick={() => setForm({
                ...form, filtros: [...form.filtros, { clave: 'prioridad', valor: '' }],
              })}>
                + Añadir
              </Button>
            </Box>
            {form.filtros.map((f, i) => (
              <Box key={i} sx={{ display: 'flex', gap: 1, mb: 1, alignItems: 'center' }}>
                <TextField select size="small" value={f.clave} sx={{ minWidth: 210 }}
                  onChange={(e) => setFiltro(i, { clave: e.target.value })}>
                  {Object.entries(QUEUE_FILTERS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
                </TextField>
                <TextField
                  size="small" label="Valor" value={f.valor || ''} sx={{ flex: 1 }}
                  onChange={(e) => setFiltro(i, { valor: e.target.value })}
                />
                <IconButton size="small" onClick={() => setForm({
                  ...form, filtros: form.filtros.filter((_, j) => j !== i),
                })}>
                  <Trash size={15} weight="bold" />
                </IconButton>
              </Box>
            ))}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} disabled={busy}>Cancelar</Button>
          <Button variant="contained" onClick={save} disabled={busy || !form.nombre.trim()}>
            {editId ? 'Guardar' : 'Crear cola'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

// ─────────────────────────── informes (los 5 estándar) ───────────────────────────

function Kpi({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <Paper variant="outlined" sx={{ p: 1.5, minWidth: 140, flex: '1 1 140px' }}>
      <Typography variant="caption" color="text.secondary">{label}</Typography>
      <Typography variant="h6">{value}</Typography>
      {sub && <Typography variant="caption" color="text.secondary">{sub}</Typography>}
    </Paper>
  );
}

function ReportCard({ title, children, actions }: {
  title: string; children: React.ReactNode; actions?: React.ReactNode;
}) {
  return (
    <Paper variant="outlined" sx={{ p: 2.5 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Typography variant="subtitle1" fontWeight={600}>{title}</Typography>
        {actions}
      </Box>
      {children}
    </Paper>
  );
}

function MiniTable({ head, rows }: { head: string[]; rows: (React.ReactNode)[][] }) {
  if (!rows.length) return <Typography variant="body2" color="text.secondary">Sin datos.</Typography>;
  return (
    <Box component="table" sx={{ width: '100%', borderCollapse: 'collapse', '& td, & th': { py: 0.5, px: 1, textAlign: 'left', borderBottom: 1, borderColor: 'divider', fontSize: 13 } }}>
      <thead>
        <tr>{head.map((h) => <th key={h}><Typography variant="caption" fontWeight={600}>{h}</Typography></th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>{r.map((c, j) => <td key={j}><Typography variant="body2">{c ?? '—'}</Typography></td>)}</tr>
        ))}
      </tbody>
    </Box>
  );
}

function ReportsPanel({ project, onError }: { project: TicketProject | null; onError: (e: unknown) => void }) {
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [flow, setFlow] = useState<MetricsFlow | null>(null);
  const [aging, setAging] = useState<MetricsAging | null>(null);
  const [quality, setQuality] = useState<MetricsQuality | null>(null);
  const [prod, setProd] = useState<MetricsProductivity | null>(null);
  const [desde, setDesde] = useState('');
  const [hasta, setHasta] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    const params = {
      proyecto: project?.clave || undefined,
      desde: desde || undefined,
      hasta: hasta || undefined,
    };
    try {
      const [s, f, a, q, p] = await Promise.all([
        ticketsApi.metricsSummary(params),
        ticketsApi.metricsFlow({ ...params, granularidad: 'semana' }),
        ticketsApi.metricsAging({ proyecto: params.proyecto }),
        ticketsApi.metricsQuality({ proyecto: params.proyecto }),
        ticketsApi.metricsProductivity(params),
      ]);
      setSummary(s); setFlow(f); setAging(a); setQuality(q); setProd(p);
    } catch (exc) { onError(exc); }
    finally { setLoading(false); }
  }, [project, desde, hasta, onError]);

  useEffect(() => { load(); }, [load]);

  const tt = summary?.tiempos || {};
  const dist = (k: string) => tt[k]?.n ? `${tt[k].p50} h (P90: ${tt[k].p90} h)` : '—';

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5 }}>
      <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'center', flexWrap: 'wrap' }}>
        <TextField size="small" label="Desde" type="date" value={desde}
          onChange={(e) => setDesde(e.target.value)} InputLabelProps={{ shrink: true }} sx={{ width: 160 }} />
        <TextField size="small" label="Hasta" type="date" value={hasta}
          onChange={(e) => setHasta(e.target.value)} InputLabelProps={{ shrink: true }} sx={{ width: 160 }} />
        <Button size="small" variant="outlined" onClick={load} disabled={loading}>Aplicar</Button>
        <Box sx={{ flex: 1 }} />
        <Tooltip title="Exportar tickets (dato crudo)">
          <Button size="small" variant="outlined" startIcon={<DownloadSimple size={15} weight="bold" />}
            onClick={() => ticketsApi.downloadCsv('tickets', { proyecto: project?.clave, desde, hasta }).catch(onError)}>
            Tickets CSV
          </Button>
        </Tooltip>
        <Tooltip title="Exportar el event log completo">
          <Button size="small" variant="outlined" startIcon={<DownloadSimple size={15} weight="bold" />}
            onClick={() => ticketsApi.downloadCsv('eventos', { proyecto: project?.clave, desde, hasta }).catch(onError)}>
            Eventos CSV
          </Button>
        </Tooltip>
      </Box>
      {loading && <CircularProgress size={22} />}

      {/* 8.1 · cumplimiento de SLA */}
      <ReportCard title="1 · Cumplimiento de SLA">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 2 }}>
          <Kpi label="% SLA respuesta" value={summary?.sla.respuesta.cumplimiento_pct != null ? `${summary.sla.respuesta.cumplimiento_pct}%` : '—'}
            sub={`${summary?.sla.respuesta.cumplidos ?? 0}/${summary?.sla.respuesta.evaluados ?? 0} evaluados`} />
          <Kpi label="% SLA resolución" value={summary?.sla.resolucion.cumplimiento_pct != null ? `${summary.sla.resolucion.cumplimiento_pct}%` : '—'}
            sub={`${summary?.sla.resolucion.cumplidos ?? 0}/${summary?.sla.resolucion.evaluados ?? 0} evaluados`} />
          <Kpi label="Incumplimientos" value={(summary?.sla.respuesta.incumplidos ?? 0) + (summary?.sla.resolucion.incumplidos ?? 0)} />
          <Kpi label="Pausa media" value={fmtSeg(summary?.pausa_media_seg)} />
        </Box>
        <MiniTable
          head={['Prioridad', 'Evaluados', 'Cumplidos', '%']}
          rows={Object.entries(summary?.sla.por_prioridad || {}).map(([k, v]) => [k, v.evaluados, v.cumplidos, `${v.cumplimiento_pct}%`])}
        />
        {!!Object.keys(summary?.sla.por_servicio || {}).length && (
          <Box sx={{ mt: 2 }}>
            <MiniTable
              head={['Servicio', 'Evaluados', 'Cumplidos', '%']}
              rows={Object.entries(summary?.sla.por_servicio || {}).map(([k, v]) => [k, v.evaluados, v.cumplidos, `${v.cumplimiento_pct}%`])}
            />
          </Box>
        )}
      </ReportCard>

      {/* 8.2 · volumen y flujo */}
      <ReportCard title="2 · Volumen y flujo">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 2 }}>
          <Kpi label="Total" value={summary?.volumen.total ?? '—'} />
          <Kpi label="Vivos" value={summary?.volumen.vivos ?? '—'} />
          <Kpi label="Resueltos" value={summary?.volumen.resueltos ?? '—'} />
          <Kpi label="Sin asignar" value={summary?.volumen.sin_asignar ?? '—'} />
        </Box>
        <MiniTable
          head={['Semana', 'Creados', 'Resueltos', 'Ratio salida/entrada']}
          rows={(flow?.serie || []).slice(-12).map((p) => [p.periodo, p.creados, p.resueltos, p.ratio ?? '—'])}
        />
        <Box sx={{ display: 'flex', gap: 4, mt: 2, flexWrap: 'wrap' }}>
          <Box>
            <Typography variant="caption" fontWeight={600}>Por canal</Typography>
            <MiniTable head={['Canal', 'N']} rows={Object.entries(flow?.por_canal || {}).map(([k, v]) => [k, v])} />
          </Box>
          <Box>
            <Typography variant="caption" fontWeight={600}>Por categoría</Typography>
            <MiniTable head={['Categoría', 'N']} rows={Object.entries(flow?.por_categoria || {}).map(([k, v]) => [k, v])} />
          </Box>
        </Box>
      </ReportCard>

      {/* 8.3 · backlog y aging */}
      <ReportCard title="3 · Backlog y antigüedad">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 2 }}>
          <Kpi label="Abiertos" value={aging?.abiertos ?? '—'} />
          {(Object.entries(aging?.tramos || {}) as [string, number][]).map(([k, v]) => (
            <Kpi key={k} label={k} value={v} />
          ))}
          <Kpi label="Sin asignar" value={aging?.sin_asignar.length ?? '—'} />
          <Kpi label="Sin actualización" value={aging?.sin_actualizar.length ?? '—'} />
          <Kpi label="SLA en riesgo" value={aging?.sla_en_riesgo.length ?? '—'} />
        </Box>
        {!!aging?.sla_en_riesgo.length && (
          <MiniTable
            head={['Ticket', 'Título', 'Prioridad', 'Estado']}
            rows={aging.sla_en_riesgo.slice(0, 15).map((t) => [t.codigo, t.titulo, t.prioridad, t.estado])}
          />
        )}
      </ReportCard>

      {/* 8.4 · calidad de resolución */}
      <ReportCard title="4 · Calidad de resolución">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 2 }}>
          <Kpi label="Tasa de reapertura" value={summary?.reaperturas.tasa != null ? `${summary.reaperturas.tasa}%` : '—'}
            sub={`${summary?.reaperturas.tickets_reabiertos ?? 0} tickets`} />
          <Kpi label="Reaperturas totales" value={summary?.reaperturas.total_reaperturas ?? '—'} />
          <Kpi label="FCR" value={summary?.fcr.tasa != null ? `${summary.fcr.tasa}%` : '—'} sub={`${summary?.fcr.n ?? 0} tickets`} />
          <Kpi label="Reasignaciones/ticket" value={summary?.reasignaciones.media_por_ticket ?? '—'} />
          <Kpi label="Escalados SLA" value={summary?.escalados_sla ?? '—'} />
        </Box>
        <Box sx={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Box>
            <Typography variant="caption" fontWeight={600}>Reaperturas por motivo</Typography>
            <MiniTable head={['Motivo', 'N']} rows={Object.entries(summary?.reaperturas.por_motivo || {}).map(([k, v]) => [k, v])} />
          </Box>
          <Box>
            <Typography variant="caption" fontWeight={600}>Tiempos (mediana / P90)</Typography>
            <MiniTable
              head={['Métrica', 'Valor']}
              rows={[
                ['FRT', dist('frt_h')],
                ['Hasta asignación', dist('asignacion_h')],
                ['TTR natural', dist('ttr_natural_h')],
                ['TTR laboral', dist('ttr_laboral_h')],
                ['TTR sin pausas', dist('ttr_sin_pausas_h')],
                ['TTR último ciclo', dist('ttr_ultimo_ciclo_h')],
                ['Resolución → cierre', dist('cierre_h')],
              ]}
            />
          </Box>
          <Box>
            <Typography variant="caption" fontWeight={600}>Tiempo por estado</Typography>
            <MiniTable
              head={['Estado', 'Horas']}
              rows={Object.entries(summary?.tiempo_por_estado_seg || {}).map(([k, v]) => [k, (v / 3600).toFixed(1)])}
            />
          </Box>
        </Box>
      </ReportCard>

      {/* 8.5 · productividad y satisfacción + higiene */}
      <ReportCard title="5 · Productividad y satisfacción">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 2 }}>
          <Kpi label="CSAT media" value={summary?.csat.media ?? '—'}
            sub={`${summary?.csat.respuestas ?? 0} respuestas · ${summary?.csat.tasa_respuesta_pct ?? '—'}% tasa`} />
          <Kpi label="Esfuerzo total" value={fmtMin(summary?.esfuerzo.total_min)} />
          <Kpi label="Interacciones/ticket" value={summary?.interacciones_media ?? '—'} />
        </Box>
        <MiniTable
          head={['Persona / agente', 'Resueltos', 'TTR med. (h)', 'TTR P90 (h)', 'FRT med. (h)', 'Reaperturas', 'Min imputados', 'CSAT']}
          rows={Object.entries(prod?.por_persona_o_agente || {}).map(([k, v]) => [
            k, v.resueltos, v.ttr_mediana_h, v.ttr_p90_h, v.frt_mediana_h, v.reaperturas, v.minutos_imputados, v.csat_media ?? '—',
          ])}
        />
      </ReportCard>

      <ReportCard title="Higiene del dato">
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>
          <Kpi label="Sin categoría" value={quality?.sin_categoria ?? '—'} sub={`de ${quality?.tickets ?? 0}`} />
          <Kpi label="Sin servicio" value={quality?.sin_servicio ?? '—'} />
          <Kpi label="Resueltos sin código" value={quality?.resueltos_sin_codigo ?? '—'} />
          <Kpi label="Reclasificados tarde" value={quality?.reclasificados_tarde ?? '—'} />
          <Kpi label="Pausas anómalas >24h" value={quality?.pausas_anomalas_24h ?? '—'} />
          <Kpi label="Cerrados sin CSAT" value={quality?.cerrados_sin_csat ?? '—'} />
        </Box>
      </ReportCard>
    </Box>
  );
}

// ─────────────────────────── SLA: calendarios, políticas y catálogos ───────────────────────────

const WEEKDAYS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];

function SlaPanel({ project, canEdit, onChanged, onError, onNotice }: {
  project: TicketProject;
  canEdit: boolean;
  onChanged: () => void;
  onError: (e: unknown) => void;
  onNotice: (m: string) => void;
}) {
  const [calendars, setCalendars] = useState<TicketCalendar[]>([]);
  const [policies, setPolicies] = useState<TicketSlaPolicy[]>([]);
  const [calOpen, setCalOpen] = useState(false);
  const [polOpen, setPolOpen] = useState(false);
  const [ventana, setVentana] = useState(project.ventana_reapertura_dias ?? 30);
  const [calDefecto, setCalDefecto] = useState('');
  const [catForm, setCatForm] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    try {
      const [c, p] = await Promise.all([ticketsApi.calendars(), ticketsApi.policies()]);
      setCalendars(c);
      setPolicies(p);
    } catch (exc) { onError(exc); }
  }, [onError]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    setVentana(project.ventana_reapertura_dias ?? 30);
    const cats = project.catalogos || ({} as TicketProject['catalogos']);
    setCatForm({
      servicios: (cats?.servicios || []).join(', '),
      causas_raiz: (cats?.causas_raiz || []).join(', '),
      categorias: Object.entries(cats?.categorias || {}).map(([k, v]) => `${k}:${v.join('|')}`).join('\n'),
    });
  }, [project]);

  const patchProject = async (fields: Record<string, unknown>) => {
    try {
      // update de proyecto vía PATCH genérico
      await ticketsApi.updateProject(project.clave, fields);
      onChanged();
      onNotice('Proyecto actualizado');
    } catch (exc) { onError(exc); }
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5 }}>
      {/* calendarios */}
      <ReportCard
        title="Calendarios laborales"
        actions={canEdit && (
          <Button size="small" variant="outlined" startIcon={<Plus size={14} weight="bold" />} onClick={() => setCalOpen(true)}>
            Nuevo calendario
          </Button>
        )}
      >
        <MiniTable
          head={['Nombre', 'Zona', 'Horario', 'Festivos', '']}
          rows={calendars.map((c) => [
            c.nombre, c.zona,
            Object.entries(c.horario?.dias || {}).map(([d, tr]) =>
              `${WEEKDAYS[Number(d)]?.slice(0, 2)} ${(tr || []).map((t) => `${t.desde}-${t.hasta}`).join('+')}`).join(' · ') || '24/7',
            (c.horario?.festivos || []).length,
            canEdit ? (
              <IconButton key="del" size="small"
                onClick={() => ticketsApi.deleteCalendar(c.id).then(load).catch(onError)}>
                <Trash size={14} weight="bold" />
              </IconButton>
            ) : '',
          ])}
        />
      </ReportCard>

      {/* políticas SLA */}
      <ReportCard
        title="Políticas de SLA"
        actions={canEdit && (
          <Button size="small" variant="outlined" startIcon={<Plus size={14} weight="bold" />} onClick={() => setPolOpen(true)}>
            Nueva política
          </Button>
        )}
      >
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
          Aplica la más específica (proyecto &gt; servicio &gt; cliente) a cada prioridad. Objetivos en minutos laborales.
        </Typography>
        <MiniTable
          head={['Ámbito', 'Prioridad', 'Servicio', 'Cliente', 'Respuesta', 'Resolución', 'Aviso/Escalado', 'Calendario', 'Activa', '']}
          rows={policies.map((p) => [
            p.proyecto || 'Global', p.prioridad, p.servicio || '—', p.cliente || '—',
            fmtMin(p.respuesta_min), fmtMin(p.resolucion_min),
            `${p.aviso_pct}%/${p.escalado_pct}%`, p.calendario || '24/7',
            canEdit ? (
              <Switch key="sw" size="small" checked={p.activa}
                onChange={(e) => ticketsApi.updatePolicy(p.id, { active: e.target.checked }).then(load).catch(onError)} />
            ) : (p.activa ? 'sí' : 'no'),
            canEdit ? (
              <IconButton key="del" size="small"
                onClick={() => ticketsApi.deletePolicy(p.id).then(load).catch(onError)}>
                <Trash size={14} weight="bold" />
              </IconButton>
            ) : '',
          ])}
        />
      </ReportCard>

      {/* calidad del dato del proyecto */}
      <ReportCard title="Proyecto · calidad del dato">
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField
            select size="small" label="Calendario por defecto" value={calDefecto}
            disabled={!canEdit}
            onChange={(e) => { setCalDefecto(e.target.value); patchProject({ calendario_defecto: e.target.value || null }); }}
          >
            <MenuItem value="">Sin calendario (24/7)</MenuItem>
            {calendars.map((c) => <MenuItem key={c.id} value={c.id}>{c.nombre}</MenuItem>)}
          </TextField>
          <TextField
            size="small" label="Ventana de reapertura (días)" type="number" value={ventana}
            inputProps={{ min: 0, max: 365 }} disabled={!canEdit}
            onChange={(e) => setVentana(Number(e.target.value))}
            onBlur={() => patchProject({ ventana_reapertura_dias: ventana })}
            helperText="Pasada la ventana, reabrir crea un ticket nuevo vinculado (recurrencia)."
          />
        </Box>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2, mt: 2 }}>
          <TextField
            size="small" label="Servicios (coma)" multiline minRows={2} value={catForm.servicios || ''}
            disabled={!canEdit}
            onChange={(e) => setCatForm({ ...catForm, servicios: e.target.value })}
          />
          <TextField
            size="small" label="Causas raíz (coma)" multiline minRows={2} value={catForm.causas_raiz || ''}
            disabled={!canEdit}
            onChange={(e) => setCatForm({ ...catForm, causas_raiz: e.target.value })}
          />
          <TextField
            size="small" label="Categorías y subcategorías" multiline minRows={3}
            value={catForm.categorias || ''} disabled={!canEdit}
            helperText={"Una por línea: «Hardware:Portátil|Monitor»"}
            onChange={(e) => setCatForm({ ...catForm, categorias: e.target.value })}
          />
        </Box>
        {canEdit && (
          <Box sx={{ mt: 1 }}>
            <Button
              size="small" variant="outlined"
              onClick={() => {
                const cats = { ...(project.catalogos || {}) };
                cats.servicios = (catForm.servicios || '').split(',').map((s) => s.trim()).filter(Boolean);
                cats.causas_raiz = (catForm.causas_raiz || '').split(',').map((s) => s.trim()).filter(Boolean);
                const categorias: Record<string, string[]> = {};
                for (const line of (catForm.categorias || '').split('\n')) {
                  const [k, subs] = line.split(':');
                  if (k?.trim()) categorias[k.trim()] = (subs || '').split('|').map((s) => s.trim()).filter(Boolean);
                }
                cats.categorias = categorias;
                patchProject({ catalogos: cats });
              }}
            >
              Guardar catálogos
            </Button>
          </Box>
        )}
      </ReportCard>

      <CalendarDialog open={calOpen} onClose={() => setCalOpen(false)} onDone={() => { setCalOpen(false); load(); }} onError={onError} />
      <PolicyDialog open={polOpen} onClose={() => setPolOpen(false)} project={project} calendars={calendars}
        onDone={() => { setPolOpen(false); load(); }} onError={onError} />
    </Box>
  );
}

function CalendarDialog({ open, onClose, onDone, onError }: {
  open: boolean; onClose: () => void; onDone: () => void; onError: (e: unknown) => void;
}) {
  const [form, setForm] = useState({ nombre: '', zona: 'Europe/Madrid', desde: '08:00', hasta: '18:00', festivos: '' });
  const [dias, setDias] = useState<boolean[]>([true, true, true, true, true, false, false]);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    try {
      const horario = {
        dias: Object.fromEntries(dias.map((on, i) => [String(i), on ? [{ desde: form.desde, hasta: form.hasta }] : []])),
        festivos: form.festivos.split(',').map((s) => s.trim()).filter(Boolean),
      };
      await ticketsApi.createCalendar({ nombre: form.nombre.trim(), zona: form.zona, horario });
      onDone();
    } catch (exc) { onError(exc); }
    finally { setBusy(false); }
  };

  return (
    <Dialog open={open} onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nuevo calendario laboral</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField size="small" label="Nombre" value={form.nombre}
            onChange={(e) => setForm({ ...form, nombre: e.target.value })} placeholder="Oficina Madrid" />
          <TextField size="small" label="Zona horaria" value={form.zona}
            onChange={(e) => setForm({ ...form, zona: e.target.value })} helperText="IANA, p. ej. Europe/Madrid" />
        </Box>
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
          {WEEKDAYS.map((d, i) => (
            <Chip
              key={d} size="small" label={d.slice(0, 2)}
              color={dias[i] ? 'primary' : 'default'} variant={dias[i] ? 'filled' : 'outlined'}
              onClick={() => setDias(dias.map((v, j) => (j === i ? !v : v)))}
            />
          ))}
        </Box>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField size="small" label="Desde" type="time" value={form.desde}
            onChange={(e) => setForm({ ...form, desde: e.target.value })} InputLabelProps={{ shrink: true }} />
          <TextField size="small" label="Hasta" type="time" value={form.hasta}
            onChange={(e) => setForm({ ...form, hasta: e.target.value })} InputLabelProps={{ shrink: true }} />
        </Box>
        <TextField
          size="small" label="Festivos (YYYY-MM-DD, separados por coma)" value={form.festivos}
          onChange={(e) => setForm({ ...form, festivos: e.target.value })}
          placeholder="2026-01-01, 2026-12-25"
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button variant="contained" onClick={submit} disabled={busy || form.nombre.trim().length < 2}>Crear</Button>
      </DialogActions>
    </Dialog>
  );
}

function PolicyDialog({ open, onClose, project, calendars, onDone, onError }: {
  open: boolean; onClose: () => void; project: TicketProject; calendars: TicketCalendar[];
  onDone: () => void; onError: (e: unknown) => void;
}) {
  const [form, setForm] = useState({
    prioridad: 'alta', ambito: 'proyecto', servicio: '', cliente: '',
    calendario_id: '', respuesta_min: '', resolucion_min: '', aviso_pct: 75, escalado_pct: 90,
  });
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    try {
      await ticketsApi.createPolicy({
        prioridad: form.prioridad,
        proyecto: form.ambito === 'proyecto' ? project.clave : undefined,
        servicio: form.servicio || undefined,
        cliente: form.cliente || undefined,
        calendario_id: form.calendario_id || undefined,
        respuesta_min: form.respuesta_min ? Number(form.respuesta_min) : undefined,
        resolucion_min: form.resolucion_min ? Number(form.resolucion_min) : undefined,
        aviso_pct: form.aviso_pct,
        escalado_pct: form.escalado_pct,
      });
      onDone();
    } catch (exc) { onError(exc); }
    finally { setBusy(false); }
  };

  return (
    <Dialog open={open} onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nueva política de SLA · {project.clave}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField select size="small" label="Prioridad" value={form.prioridad}
            onChange={(e) => setForm({ ...form, prioridad: e.target.value })}>
            {Object.entries(PRIO).map(([k, v]) => <MenuItem key={k} value={k}>{v.label}</MenuItem>)}
          </TextField>
          <TextField select size="small" label="Ámbito" value={form.ambito}
            onChange={(e) => setForm({ ...form, ambito: e.target.value })}>
            <MenuItem value="proyecto">Solo este proyecto</MenuItem>
            <MenuItem value="global">Global (todos los proyectos)</MenuItem>
          </TextField>
          <TextField size="small" label="Servicio (opcional)" value={form.servicio}
            onChange={(e) => setForm({ ...form, servicio: e.target.value })} />
          <TextField size="small" label="Cliente (opcional)" value={form.cliente}
            onChange={(e) => setForm({ ...form, cliente: e.target.value })} />
          <TextField size="small" label="SLA respuesta (min laborales)" type="number" value={form.respuesta_min}
            onChange={(e) => setForm({ ...form, respuesta_min: e.target.value })} />
          <TextField size="small" label="SLA resolución (min laborales)" type="number" value={form.resolucion_min}
            onChange={(e) => setForm({ ...form, resolucion_min: e.target.value })} />
          <TextField select size="small" label="Calendario" value={form.calendario_id}
            onChange={(e) => setForm({ ...form, calendario_id: e.target.value })}>
            <MenuItem value="">Del proyecto / 24-7</MenuItem>
            {calendars.map((c) => <MenuItem key={c.id} value={c.id}>{c.nombre}</MenuItem>)}
          </TextField>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <TextField size="small" label="Aviso %" type="number" value={form.aviso_pct}
              onChange={(e) => setForm({ ...form, aviso_pct: Number(e.target.value) })} />
            <TextField size="small" label="Escalado %" type="number" value={form.escalado_pct}
              onChange={(e) => setForm({ ...form, escalado_pct: Number(e.target.value) })} />
          </Box>
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button
          variant="contained" onClick={submit}
          disabled={busy || (!form.respuesta_min && !form.resolucion_min)}
        >
          Crear política
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── cuadros de mando (KPIs) ───────────────────────────

const ESTADO_LABEL: Record<string, string> = {
  pendiente: 'Pendiente', en_curso: 'En curso', en_espera: 'En espera',
  en_revision: 'En revisión', resuelto: 'Resuelto', cerrado: 'Cerrado',
};

function pctIntent(v: number | null | undefined, ok = 95, warn = 85) {
  if (v == null) return 'neutral' as const;
  return v >= ok ? 'success' as const : v >= warn ? 'warning' as const : 'error' as const;
}

function nIntent(v: number | null | undefined) {
  if (v == null) return 'neutral' as const;
  return v > 0 ? 'warning' as const : 'success' as const;
}

const fmtH = (v: number | null | undefined) => (v == null ? '—' : `${v} h`);

type DashVista = 'operativo' | 'servicio' | 'gestion' | 'mapa';

function DashboardsPanel({ project, onOpen, onError }: {
  project: TicketProject | null;
  onOpen: (id: string) => void;
  onError: (e: unknown) => void;
}) {
  const [vista, setVista] = useState<DashVista>('operativo');
  const [dias, setDias] = useState(90);
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [flow, setFlow] = useState<MetricsFlow | null>(null);
  const [aging, setAging] = useState<MetricsAging | null>(null);
  const [prod, setProd] = useState<MetricsProductivity | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    const desde = new Date(Date.now() - dias * 86400000).toISOString().slice(0, 10);
    const params = { proyecto: project?.clave || undefined, desde };
    try {
      const [s, f, a, p] = await Promise.all([
        ticketsApi.metricsSummary(params),
        ticketsApi.metricsFlow({ ...params, granularidad: dias > 45 ? 'semana' : 'dia' }),
        ticketsApi.metricsAging({ proyecto: params.proyecto }),
        ticketsApi.metricsProductivity(params),
      ]);
      setSummary(s); setFlow(f); setAging(a); setProd(p);
    } catch (exc) { onError(exc); }
    finally { setLoading(false); }
  }, [project, dias, onError]);

  useEffect(() => { load(); }, [load]);

  const tt = summary?.tiempos || {};
  const slaR = summary?.sla.resolucion;
  const slaF = summary?.sla.respuesta;
  const pal = colors.chartPalette;
  const tramos = aging?.tramos || {};

  const estadoDonut = Object.entries(aging?.por_estado || {}).map(([k, v], i) => ({
    label: ESTADO_LABEL[k] || k, value: v, color: pal[i % pal.length],
  }));

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2.5 }}>
      <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'center', flexWrap: 'wrap' }}>
        <Tabs value={vista} onChange={(_, v) => setVista(v)} sx={{ minHeight: 36 }}>
          <Tab value="operativo" label="Operativo" sx={{ minHeight: 36, py: 0.5 }} />
          <Tab value="servicio" label="Servicio y SLA" sx={{ minHeight: 36, py: 0.5 }} />
          <Tab value="gestion" label="Gestión y calidad" sx={{ minHeight: 36, py: 0.5 }} />
          <Tab value="mapa" label="Mapa de flujo" sx={{ minHeight: 36, py: 0.5 }} />
        </Tabs>
        <Box sx={{ flex: 1 }} />
        <TextField select size="small" label="Periodo" value={dias}
          onChange={(e) => setDias(Number(e.target.value))} sx={{ width: 140 }}>
          <MenuItem value={30}>30 días</MenuItem>
          <MenuItem value={60}>60 días</MenuItem>
          <MenuItem value={90}>90 días</MenuItem>
          <MenuItem value={120}>120 días</MenuItem>
        </TextField>
        {loading && <CircularProgress size={20} />}
      </Box>

      {vista === 'operativo' && (
        <>
          <KpiStrip layout="grid" md="auto" cellVariant="card" items={[
            { label: 'Abiertos', value: aging?.abiertos ?? '—' },
            { label: 'Sin asignar', value: aging?.sin_asignar.length ?? '—', intent: nIntent(aging?.sin_asignar.length) },
            { label: 'En pausa (tercero)', value: aging?.en_pausa.length ?? '—' },
            { label: 'SLA en riesgo', value: aging?.sla_en_riesgo.length ?? '—', intent: nIntent(aging?.sla_en_riesgo.length) },
            { label: 'Sin tocar ≥7 días', value: aging?.sin_actualizar.length ?? '—', intent: nIntent(aging?.sin_actualizar.length) },
            { label: 'Antigüedad >30 d', value: tramos['>30d'] ?? '—' },
          ]} />
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
            <ReportCard title="Cola por estado">
              <Donut segments={estadoDonut} center={aging ? `${aging.abiertos} abiertos` : '—'} />
            </ReportCard>
            <ReportCard title="Antigüedad de la cola">
              <BarList items={['0-2d', '3-7d', '8-30d', '>30d'].map((k) => ({
                label: k, value: tramos[k] || 0,
                color: k === '>30d' ? pal[6] : undefined,
              }))} />
            </ReportCard>
            <ReportCard title="Por prioridad">
              <BarList items={Object.entries(aging?.por_prioridad || {})
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => ({ label: PRIO[k]?.label || k, value: v }))} />
            </ReportCard>
            <ReportCard title="SLA en riesgo">
              <MiniTable
                head={['Ticket', 'Prioridad', 'Estado', '']}
                rows={(aging?.sla_en_riesgo || []).slice(0, 8).map((t) => [
                  t.codigo, PRIO[t.prioridad]?.label || t.prioridad,
                  ESTADO_LABEL[t.estado] || t.estado,
                  <Button key={t.id} size="small" onClick={() => onOpen(t.id)}>Abrir</Button>,
                ])}
              />
            </ReportCard>
          </Box>
        </>
      )}

      {vista === 'servicio' && (
        <>
          <KpiStrip layout="grid" md="auto" cellVariant="card" items={[
            { label: '% SLA resolución', value: slaR?.cumplimiento_pct != null ? `${slaR.cumplimiento_pct}%` : '—',
              extras: [`${slaR?.cumplidos ?? 0}/${slaR?.evaluados ?? 0} evaluados`],
              intent: pctIntent(slaR?.cumplimiento_pct) },
            { label: '% SLA 1ª respuesta', value: slaF?.cumplimiento_pct != null ? `${slaF.cumplimiento_pct}%` : '—',
              extras: [`${slaF?.cumplidos ?? 0}/${slaF?.evaluados ?? 0} evaluados`],
              intent: pctIntent(slaF?.cumplimiento_pct) },
            { label: 'FRT (P50)', value: fmtH(tt.frt_h?.p50), extras: [`P90: ${fmtH(tt.frt_h?.p90)}`] },
            { label: 'TTR natural (P50)', value: fmtH(tt.ttr_natural_h?.p50), extras: [`P90: ${fmtH(tt.ttr_natural_h?.p90)}`] },
            { label: 'TTR laboral (P50)', value: fmtH(tt.ttr_laboral_h?.p50), extras: [`P90: ${fmtH(tt.ttr_laboral_h?.p90)}`] },
            { label: 'Escalados SLA', value: summary?.escalados_sla ?? '—',
              intent: nIntent(summary?.escalados_sla) },
          ]} />
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
            <ReportCard title="Cumplimiento por prioridad">
              <BarList formatValue={(v) => `${v}%`}
                items={Object.entries(summary?.sla.por_prioridad || {}).map(([k, v]) => ({
                  label: PRIO[k]?.label || k, value: v.cumplimiento_pct,
                  hint: `${v.cumplidos}/${v.evaluados} cumplidos`,
                }))} />
            </ReportCard>
            <ReportCard title="Cumplimiento por servicio">
              <BarList formatValue={(v) => `${v}%`} maxItems={10}
                items={Object.entries(summary?.sla.por_servicio || {})
                  .sort((a, b) => b[1].evaluados - a[1].evaluados)
                  .map(([k, v]) => ({ label: k, value: v.cumplimiento_pct, hint: `${v.evaluados} evaluados` }))} />
            </ReportCard>
            <ReportCard title="Tiempo medio por estado">
              <BarList formatValue={(v) => `${(v / 3600).toFixed(1)} h`}
                items={Object.entries(summary?.tiempo_por_estado_seg || {})
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, v]) => ({ label: ESTADO_LABEL[k] || k, value: v }))} />
            </ReportCard>
            <ReportCard title="Cumplimiento por cliente">
              <MiniTable
                head={['Cliente', 'Evaluados', 'Cumplidos', '%']}
                rows={Object.entries(summary?.sla.por_cliente || {})
                  .sort((a, b) => b[1].evaluados - a[1].evaluados).slice(0, 8)
                  .map(([k, v]) => [k, v.evaluados, v.cumplidos, `${v.cumplimiento_pct}%`])}
              />
            </ReportCard>
          </Box>
        </>
      )}

      {vista === 'gestion' && (
        <>
          <KpiStrip layout="grid" md="auto" cellVariant="card" items={[
            { label: 'Tasa de reapertura', value: summary?.reaperturas.tasa != null ? `${summary.reaperturas.tasa}%` : '—',
              extras: [`${summary?.reaperturas.total_reaperturas ?? 0} reaperturas`],
              intent: summary?.reaperturas.tasa != null && summary.reaperturas.tasa > 15 ? 'error' : 'success' },
            { label: 'FCR', value: summary?.fcr.tasa != null ? `${summary.fcr.tasa}%` : '—',
              extras: [`${summary?.fcr.n ?? 0} tickets a la primera`],
              intent: pctIntent(summary?.fcr.tasa, 70, 50) },
            { label: 'Reasignaciones / ticket', value: summary?.reasignaciones.media_por_ticket ?? '—',
              extras: [`${summary?.reasignaciones.total ?? 0} en total`] },
            { label: 'CSAT medio', value: summary?.csat.media != null ? `${summary.csat.media}/5` : '—',
              extras: [`${summary?.csat.respuestas ?? 0} respuestas (${summary?.csat.tasa_respuesta_pct ?? 0}%)`],
              intent: pctIntent(summary?.csat.media, 4.4, 3.6) },
            { label: 'Esfuerzo imputado', value: summary ? `${Math.round((summary.esfuerzo.total_min || 0) / 60)} h` : '—' },
            { label: 'Interacciones / ticket', value: summary?.interacciones_media ?? '—' },
          ]} />
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
            <Box sx={{ gridColumn: '1 / -1' }}>
              <ReportCard title="Entrada vs. salida">
                <AreaChart
                  labels={(flow?.serie || []).map((s) => s.periodo)}
                  series={[
                    { label: 'Creados', color: pal[3], values: (flow?.serie || []).map((s) => s.creados) },
                    { label: 'Resueltos', color: pal[4], values: (flow?.serie || []).map((s) => s.resueltos) },
                  ]}
                  formatX={(l) => l.replace(/^\d{4}-/, '')}
                />
              </ReportCard>
            </Box>
            <ReportCard title="Reaperturas por motivo">
              <BarList items={Object.entries(summary?.reaperturas.por_motivo || {})
                .sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: k, value: v }))} />
            </ReportCard>
            <ReportCard title="Canal de entrada">
              <BarList items={Object.entries(flow?.por_canal || {})
                .sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: k, value: v }))} />
            </ReportCard>
            <ReportCard title="Esfuerzo por persona o agente">
              <BarList formatValue={(v) => `${(v / 60).toFixed(0)} h`} maxItems={10}
                items={Object.entries(summary?.esfuerzo.minutos_por_actor || {})
                  .sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: k, value: v }))} />
            </ReportCard>
            <ReportCard title="Productividad">
              <MiniTable
                head={['Responsable', 'Resueltos', 'TTR med.', 'Reapert.', 'CSAT']}
                rows={Object.entries(prod?.por_persona_o_agente || {})
                  .sort((a, b) => b[1].resueltos - a[1].resueltos).slice(0, 10)
                  .map(([k, v]) => [
                    k, v.resueltos, v.ttr_mediana_h != null ? `${v.ttr_mediana_h} h` : '—',
                    v.reaperturas, v.csat_media != null ? v.csat_media : '—',
                  ])}
              />
            </ReportCard>
          </Box>
        </>
      )}

      {vista === 'mapa' && <MapaPanel dias={dias} onError={onError} />}
    </Box>
  );
}

/* ── Mapa de flujo: nacimiento, traspasos y vínculos entre proyectos ── */

function MapaPanel({ dias, onError }: { dias: number; onError: (e: unknown) => void }) {
  const [mapa, setMapa] = useState<MetricsMapa | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    const desde = new Date(Date.now() - dias * 86400000).toISOString().slice(0, 10);
    ticketsApi.metricsMapa({ desde })
      .then((m) => { if (alive) setMapa(m); })
      .catch(onError)
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [dias, onError]);

  const pal = colors.chartPalette;
  const respColor = useCallback((tipo: string) => ({
    agente: pal[5], persona: pal[2], sin_asignar: colors.text.disabled,
  } as Record<string, string>)[tipo] || pal[1], [pal]);
  const respMeta = useMemo(() => {
    const m = new Map<string, { tipo: string; equipo: string | null }>();
    (mapa?.responsables || []).forEach((r) => m.set(r.id, { tipo: r.tipo, equipo: r.equipo }));
    return m;
  }, [mapa]);

  const traspasosTot = (mapa?.traspasos || []).reduce((s, e) => s + e.n, 0);
  const entreTot = (mapa?.entre_proyectos || []).reduce((s, e) => s + e.n, 0);

  // Diagrama principal: Origen → Proyecto → Responsable.
  const mainCols = useMemo(() => ([
    { title: 'Nace en (canal)', nodes: (mapa?.origenes || []).map((o, i) => ({
        id: `c0:${o.id}`, label: o.nombre, color: pal[(i + 4) % pal.length] })) },
    { title: 'Proyecto', nodes: (mapa?.proyectos || []).map((p) => ({
        id: `c1:${p.key}`, label: `${p.key} · ${p.nombre}`, sub: p.equipo || 'sin equipo',
        color: p.equipo_color || pal[0] })) },
    { title: 'Responsable actual', nodes: (mapa?.responsables || []).map((r) => ({
        id: `c2:${r.id}`, label: r.nombre, sub: r.equipo || r.tipo,
        color: respColor(r.tipo) })) },
  ]), [mapa, pal, respColor]);

  const mainLinks = useMemo(() => ([
    ...(mapa?.flujos.nacimiento || []).map((f) => ({ from: `c0:${f.desde}`, to: `c1:${f.hasta}`, value: f.n })),
    ...(mapa?.flujos.destino || []).map((f) => ({ from: `c1:${f.desde}`, to: `c2:${f.hasta}`, value: f.n })),
  ]), [mapa]);

  // Traspasos: quién lo pasa → quién lo recibe (eventos de asignación).
  const handCols = useMemo(() => {
    const hand = new Map<string, number>();
    const recv = new Map<string, number>();
    (mapa?.traspasos || []).forEach((e) => {
      hand.set(e.desde, (hand.get(e.desde) || 0) + e.n);
      recv.set(e.hasta, (recv.get(e.hasta) || 0) + e.n);
    });
    const nodeOf = (id: string, prefix: string) => {
      const meta = respMeta.get(id);
      return { id: `${prefix}:${id}`, label: id, sub: meta?.equipo || meta?.tipo || '',
               color: respColor(meta?.tipo || 'persona') };
    };
    return [
      { title: 'Quién lo pasa', nodes: [...hand.keys()].map((k) => nodeOf(k, 'hp')) },
      { title: 'Quién lo recibe', nodes: [...recv.keys()].map((k) => nodeOf(k, 'hr')) },
    ];
  }, [mapa, respMeta, respColor]);

  const handLinks = useMemo(() => (mapa?.traspasos || [])
    .map((e) => ({ from: `hp:${e.desde}`, to: `hr:${e.hasta}`, value: e.n })), [mapa]);

  // Entre proyectos: vínculos cuyos extremos cuelgan de proyectos distintos.
  const projColor = useMemo(() => {
    const m = new Map<string, string>();
    (mapa?.proyectos || []).forEach((p) => m.set(p.key, p.equipo_color || pal[0]));
    return m;
  }, [mapa, pal]);

  const xpCols = useMemo(() => {
    const out = new Set<string>();
    const inn = new Set<string>();
    (mapa?.entre_proyectos || []).forEach((e) => { out.add(e.desde); inn.add(e.hasta); });
    return [
      { title: 'Proyecto origen', nodes: [...out].map((k) => ({ id: `xo:${k}`, label: k, color: projColor.get(k) || pal[0] })) },
      { title: 'Proyecto destino', nodes: [...inn].map((k) => ({ id: `xd:${k}`, label: k, color: projColor.get(k) || pal[0] })) },
    ];
  }, [mapa, projColor, pal]);

  const xpLinks = useMemo(() => (mapa?.entre_proyectos || [])
    .map((e) => ({ from: `xo:${e.desde}`, to: `xd:${e.hasta}`, value: e.n })), [mapa]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <KpiStrip layout="grid" md="auto" cellVariant="card" items={[
        { label: 'Tickets en periodo', value: mapa?.total ?? '—' },
        { label: 'Proyectos', value: mapa?.proyectos.length ?? '—' },
        { label: 'Equipos', value: mapa?.equipos.length ?? '—' },
        { label: 'Responsables', value: mapa?.responsables.length ?? '—' },
        { label: 'Traspasos', value: traspasosTot },
        { label: 'Vínculos entre proyectos', value: entreTot },
      ]} />

      <ReportCard title="Ciclo de vida: dónde nacen, en qué proyecto y quién los tiene">
        {loading && !mapa ? <CircularProgress size={20} /> : (
          <Sankey columns={mainCols} links={mainLinks} height={Math.max(320, 26 * Math.max(
            mainCols[0].nodes.length, mainCols[1].nodes.length, mainCols[2].nodes.length))} />
        )}
      </ReportCard>

      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
        <ReportCard title="Traspasos entre personas y agentes">
          {handLinks.length === 0
            ? <Typography variant="body2" color="text.secondary">Sin traspasos en el periodo.</Typography>
            : <Sankey columns={handCols} links={handLinks}
                      height={Math.max(260, 26 * Math.max(handCols[0].nodes.length, handCols[1].nodes.length))} />}
        </ReportCard>
        <ReportCard title="Vínculos entre proyectos">
          {xpLinks.length === 0
            ? <Typography variant="body2" color="text.secondary">Sin vínculos entre proyectos en el periodo.</Typography>
            : <>
                <Sankey columns={xpCols} links={xpLinks}
                        height={Math.max(200, 26 * Math.max(xpCols[0].nodes.length, xpCols[1].nodes.length))} />
                <MiniTable
                  head={['Origen', 'Destino', 'Vínculos', 'Tipos']}
                  rows={(mapa?.entre_proyectos || []).map((e) => [
                    e.desde, e.hasta, e.n,
                    Object.entries(e.tipos).map(([k, v]) => `${k}×${v}`).join(', '),
                  ])}
                />
              </>}
        </ReportCard>
      </Box>
    </Box>
  );
}
