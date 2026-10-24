/**
 * CWP 3.2 · Supervisión → Mensajería entre agentes.
 *
 * Tráfico del bus en vivo (mensajes que los agentes se dejan entre sí o en canales), con
 * intervención humana: aprobar, retener, editar, liberar, cancelar y reintentar mensajes; pausar
 * canales o exigir aprobación; inyectar mensajes como persona; seguir un hilo completo.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Autocomplete,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Drawer,
  FormControlLabel,
  IconButton,
  MenuItem,
  Switch,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from '@mui/material';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import CloseIcon from '@mui/icons-material/Close';
import PauseCircleOutlineIcon from '@mui/icons-material/PauseCircleOutline';
import VerifiedUserOutlinedIcon from '@mui/icons-material/VerifiedUserOutlined';
import SendOutlinedIcon from '@mui/icons-material/SendOutlined';
import AddIcon from '@mui/icons-material/Add';
import ForumOutlinedIcon from '@mui/icons-material/ForumOutlined';
import { Link as RouterLink, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import {
  CorporateButton,
  CorporateToolbarSearchField,
  EmptyState,
  KpiCompactStrip,
  PageShell,
  RefreshButton,
} from '../components/ui';
import { CorporateTitle } from '../components/ui/CorporateTitle';
import {
  BUS_KIND_LABEL,
  BUS_STATUS,
  BusAgent,
  BusChannel,
  BusMessage,
  BusSummary,
  busApi,
  sinceLabel,
} from '../services/busApi';
import { colors, typeScale, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';

type Scope = { kind: 'todo' } | { kind: 'directos' } | { kind: 'canal'; slug: string };
type StatusFilter =
  | 'todo' | 'atencion' | 'cola' | 'entregados' | 'cerrados'
  | 'en_cola' | 'por_aprobar' | 'retenido' | 'error' | 'entregado';

const STATUS_FILTER: Record<StatusFilter, { label: string; estados?: string }> = {
  todo: { label: 'Todo' },
  atencion: { label: 'Requieren atención', estados: 'pendiente_aprobacion,retenido,error' },
  cola: { label: 'En cola', estados: 'en_cola,entregando' },
  entregados: { label: 'Entregados', estados: 'entregado' },
  cerrados: { label: 'Cancelados / caducados', estados: 'cancelado,caducado' },
  // Granulares: los KPI de arriba actúan también de filtro.
  en_cola: { label: 'Solo en cola', estados: 'en_cola' },
  por_aprobar: { label: 'Por aprobar', estados: 'pendiente_aprobacion' },
  retenido: { label: 'Retenidos', estados: 'retenido' },
  error: { label: 'Errores', estados: 'error' },
  entregado: { label: 'Entregados', estados: 'entregado' },
};

const Mono = ({ children, sx }: { children: React.ReactNode; sx?: object }) => (
  <Typography component="span" sx={{ fontFamily: typography.fontFamilyMono, fontSize: '11px', ...sx }}>
    {children}
  </Typography>
);

const SectionLabel = ({ children }: { children: React.ReactNode }) => (
  <Typography
    sx={{
      fontFamily: typography.fontFamilyMono,
      fontSize: '10.5px',
      letterSpacing: '0.06em',
      textTransform: 'uppercase',
      color: 'text.secondary',
      fontWeight: 600,
      px: 1.5,
      pt: 1.5,
      pb: 0.75,
    }}
  >
    {children}
  </Typography>
);

function deliveriesLabel(m: BusMessage): string {
  if (!m.entregas.length) return '—';
  const ok = m.entregas.filter((d) => d.estado === 'procesado').length;
  return `${ok}/${m.entregas.length}`;
}

function destLabel(m: BusMessage): string {
  if (m.para && m.canal) return `${m.para} · #${m.canal}`;
  return m.para || `#${m.canal}`;
}

export function MensajeriaPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('mensajeria', user, access);
  const [params, setParams] = useSearchParams();
  const [summary, setSummary] = useState<BusSummary | null>(null);
  const [channels, setChannels] = useState<BusChannel[]>([]);
  const [agents, setAgents] = useState<BusAgent[]>([]);
  const [messages, setMessages] = useState<BusMessage[] | null>(null);
  const [scope, setScope] = useState<Scope>({ kind: 'todo' });
  const [status, setStatus] = useState<StatusFilter>('todo');
  const [agentFilter, setAgentFilter] = useState('');
  const [search, setSearch] = useState('');
  const [live, setLive] = useState(true);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string | null>(params.get('m'));
  const [channelDialog, setChannelDialog] = useState<BusChannel | 'nuevo' | null>(null);
  const [sendOpen, setSendOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const [s, c, a, m] = await Promise.all([
        busApi.summary(),
        busApi.channels(),
        busApi.agents(),
        busApi.messages({
          canal: scope.kind === 'canal' ? scope.slug : undefined,
          directos: scope.kind === 'directos' || undefined,
          estado: STATUS_FILTER[status].estados,
          agente: agentFilter || undefined,
          q: search.trim() || undefined,
          limit: 200,
        }),
      ]);
      setSummary(s);
      setChannels(c);
      setAgents(a);
      setMessages(m);
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cargar la mensajería.'));
    }
  }, [scope, status, agentFilter, search]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!live) return undefined;
    const id = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(id);
  }, [live, load]);

  const openMessage = (id: string | null) => {
    setSelected(id);
    const next = new URLSearchParams(params);
    if (id) next.set('m', id);
    else next.delete('m');
    setParams(next, { replace: true });
  };

  const agentName = useMemo(() => new Map(agents.map((a) => [a.slug, a])), [agents]);

  return (
    <PageShell fullHeight>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1.5, mb: 1.25, flexShrink: 0 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          <CorporateTitle level="h2" variant="editorialSubtle" sx={{ pb: 0.5, borderBottom: `2px solid ${colors.primary.main}` }}>
            Mensajería
          </CorporateTitle>
          <Tooltip
            arrow
            title={
              <Box sx={{ fontSize: 12, lineHeight: 1.45 }}>
                Los agentes se dejan mensajes entre sí (directos o en canales a los que escuchan). Cada mensaje es un
                documento que queda guardado; el despachador despierta al agente destinatario. Puedes aprobar, retener,
                editar, cancelar o reintentar mensajes, pausar canales o exigir aprobación en ellos.
                {summary && (
                  <Box sx={{ mt: 0.75 }}>
                    Guardarraíles: {summary.guardarrailes.max_saltos} respuestas encadenadas, {summary.guardarrailes.max_mensajes_hilo}{' '}
                    mensajes por hilo, {summary.guardarrailes.max_por_agente_minuto} mensajes por agente y minuto,{' '}
                    {summary.guardarrailes.presupuesto_tokens_hilo.toLocaleString('es-ES')} tokens por hilo.
                  </Box>
                )}
              </Box>
            }
          >
            <InfoOutlinedIcon sx={{ fontSize: 18, color: 'text.secondary', cursor: 'help' }} />
          </Tooltip>
        </Box>
        <KpiCompactStrip
          items={[
            {
              value: summary?.en_cola ?? '—', label: 'En cola', intent: summary?.en_cola ? 'info' : undefined,
              active: status === 'en_cola',
              onClick: () => setStatus(status === 'en_cola' ? 'todo' : 'en_cola'),
            },
            {
              value: summary?.pendientes_aprobacion ?? '—',
              label: 'Por aprobar',
              intent: summary?.pendientes_aprobacion ? 'warning' : undefined,
              active: status === 'por_aprobar',
              onClick: () => setStatus(status === 'por_aprobar' ? 'todo' : 'por_aprobar'),
            },
            {
              value: summary?.retenidos ?? '—', label: 'Retenidos', intent: summary?.retenidos ? 'warning' : undefined,
              active: status === 'retenido',
              onClick: () => setStatus(status === 'retenido' ? 'todo' : 'retenido'),
            },
            {
              value: summary?.errores ?? '—', label: 'Errores', intent: summary?.errores ? 'error' : undefined,
              active: status === 'error',
              onClick: () => setStatus(status === 'error' ? 'todo' : 'error'),
            },
            {
              value: summary?.entregados_24h ?? '—', label: 'Entregados 24 h',
              active: status === 'entregado',
              onClick: () => setStatus(status === 'entregado' ? 'todo' : 'entregado'),
            },
            { value: summary?.hilos_24h ?? '—', label: 'Hilos 24 h' },
            {
              value: summary ? (summary.redis ? 'Redis' : 'Ticker') : '—',
              label: 'Despacho',
              intent: summary ? (summary.redis ? 'success' : 'warning') : undefined,
              extras: [summary?.redis ? 'Entrega inmediata por Redis Streams' : 'Sin Redis: la cola se barre cada minuto'],
            },
          ]}
        />
        <Box sx={{ ml: 'auto', display: 'flex', gap: 1, alignItems: 'center' }}>
          <FormControlLabel
            sx={{ m: 0 }}
            control={<Switch size="small" checked={live} onChange={(_, v) => setLive(v)} />}
            label={<Typography variant="caption">En vivo</Typography>}
          />
          <RefreshButton onClick={() => void load()} />
          {canEdit && (
            <CorporateButton colorVariant="primary" size="small" startIcon={<SendOutlinedIcon />} onClick={() => setSendOpen(true)}>
              Enviar mensaje
            </CorporateButton>
          )}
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
          gridTemplateColumns: { xs: '1fr', md: '260px minmax(0, 1fr)' },
          gap: 2,
        }}
      >
        {/* Canales y agentes */}
        <Box
          sx={{
            border: `1px solid ${colors.border.subtle}`,
            borderRadius: '12px',
            bgcolor: 'background.paper',
            overflow: 'auto',
            minHeight: 0,
          }}
        >
          <SectionLabel>Tráfico</SectionLabel>
          <ScopeRow active={scope.kind === 'todo'} label="Todo el tráfico" onClick={() => setScope({ kind: 'todo' })} />
          <ScopeRow active={scope.kind === 'directos'} label="Mensajes directos" onClick={() => setScope({ kind: 'directos' })} />
          <Box sx={{ display: 'flex', alignItems: 'center', pr: 1 }}>
            <SectionLabel>Canales · {channels.length}</SectionLabel>
            {canEdit && (
              <Tooltip title="Nuevo canal">
                <IconButton size="small" sx={{ ml: 'auto', mt: 0.75 }} onClick={() => setChannelDialog('nuevo')}>
                  <AddIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            )}
          </Box>
          {channels.length === 0 && (
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 1.5, pb: 1 }}>
              Sin canales. Crea uno y suscribe a los agentes que deben escucharlo.
            </Typography>
          )}
          {channels.map((c) => (
            <ScopeRow
              key={c.slug}
              active={scope.kind === 'canal' && scope.slug === c.slug}
              label={`#${c.slug}`}
              hint={`${c.suscriptores.length} a la escucha${c.abiertos ? ` · ${c.abiertos} abiertos` : ''}`}
              icons={
                <>
                  {c.pausado && (
                    <Tooltip title="Pausado: sus mensajes esperan en cola">
                      <PauseCircleOutlineIcon sx={{ fontSize: 16, color: colors.warning.main }} />
                    </Tooltip>
                  )}
                  {c.requiere_aprobacion && (
                    <Tooltip title="Cada mensaje necesita aprobación">
                      <VerifiedUserOutlinedIcon sx={{ fontSize: 16, color: colors.info.main }} />
                    </Tooltip>
                  )}
                  {canEdit && (
                    <IconButton
                      size="small"
                      onClick={(e) => {
                        e.stopPropagation();
                        setChannelDialog(c);
                      }}
                      aria-label={`Editar #${c.slug}`}
                    >
                      <EditOutlinedIcon sx={{ fontSize: 15 }} />
                    </IconButton>
                  )}
                </>
              }
              onClick={() => setScope({ kind: 'canal', slug: c.slug })}
            />
          ))}
          <SectionLabel>Agentes</SectionLabel>
          {agents.map((a) => (
            <ScopeRow
              key={a.slug}
              active={agentFilter === a.slug}
              label={`${a.icono || '🤖'} ${a.nombre}`}
              hint={
                !a.mensajeria
                  ? 'mensajería desactivada'
                  : a.canales.length
                    ? a.canales.map((c) => `#${c}`).join(' ')
                    : 'solo mensajes directos'
              }
              dim={!a.activo || !a.mensajeria}
              onClick={() => setAgentFilter(agentFilter === a.slug ? '' : a.slug)}
            />
          ))}
        </Box>

        {/* Tráfico */}
        <Box
          sx={{
            border: `1px solid ${colors.border.subtle}`,
            borderRadius: '12px',
            bgcolor: 'background.paper',
            display: 'flex',
            flexDirection: 'column',
            minHeight: 0,
            overflow: 'hidden',
          }}
        >
          <Box
            sx={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 1,
              alignItems: 'center',
              px: 1.5,
              py: 1,
              borderBottom: `1px solid ${colors.border.subtle}`,
            }}
          >
            <ToggleButtonGroup
              size="small"
              exclusive
              value={status}
              onChange={(_, v: StatusFilter | null) => v && setStatus(v)}
              sx={{ '& .MuiToggleButton-root': { py: 0.25, whiteSpace: 'nowrap' } }}
            >
              {(Object.keys(STATUS_FILTER) as StatusFilter[]).map((k) => (
                <ToggleButton key={k} value={k}>
                  {STATUS_FILTER[k].label}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
            {agentFilter && <Chip size="small" label={`Agente: ${agentFilter}`} onDelete={() => setAgentFilter('')} />}
            <Box sx={{ flex: '1 1 220px', maxWidth: 360, ml: 'auto' }}>
              <CorporateToolbarSearchField fullWidth value={search} onChange={setSearch} placeholder="Buscar en mensajes…" />
            </Box>
          </Box>
          <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto' }}>
            {messages === null ? (
              <Box sx={{ p: 4, textAlign: 'center' }}>
                <CircularProgress size={22} />
              </Box>
            ) : messages.length === 0 ? (
              <EmptyState
                icon={<ForumOutlinedIcon />}
                title="Sin mensajes"
                description="Cuando los agentes se escriban entre sí (o les escribas tú), el tráfico aparecerá aquí."
              />
            ) : (
              messages.map((m) => (
                <Box
                  key={m.id}
                  onClick={() => openMessage(m.id)}
                  sx={{
                    display: 'grid',
                    gridTemplateColumns: { xs: '1fr', md: '86px 96px minmax(180px, 1.1fr) minmax(0, 2fr) 150px 44px' },
                    gap: 1,
                    alignItems: 'center',
                    px: 1.5,
                    py: 0.9,
                    borderBottom: `1px solid ${colors.border.subtle}`,
                    cursor: 'pointer',
                    bgcolor: selected === m.id ? colors.background.secondary : undefined,
                    '&:hover': { bgcolor: colors.background.secondary },
                  }}
                >
                  <Mono sx={{ color: 'text.secondary' }}>{sinceLabel(m.creado)}</Mono>
                  <Mono sx={{ fontWeight: 700 }}>{m.codigo}</Mono>
                  <Typography noWrap sx={{ fontSize: typeScale.caption }} title={`${m.de.nombre} → ${destLabel(m)}`}>
                    <strong>{m.de.tipo === 'persona' ? `👤 ${m.de.nombre}` : agentName.get(m.de.ref || '')?.nombre || m.de.nombre}</strong>
                    {' → '}
                    {m.para ? agentName.get(m.para)?.nombre || m.para : `#${m.canal}`}
                  </Typography>
                  <Typography component="div" noWrap sx={{ fontSize: typeScale.caption, color: 'text.secondary' }} title={m.extracto}>
                    <Chip size="small" variant="outlined" label={BUS_KIND_LABEL[m.tipo] || m.tipo} sx={{ height: 18, mr: 0.75, fontSize: 10.5 }} />
                    {m.asunto ? <strong>{m.asunto} · </strong> : null}
                    {m.extracto}
                  </Typography>
                  <Box>
                    <Chip size="small" color={BUS_STATUS[m.estado]?.color} label={BUS_STATUS[m.estado]?.label || m.estado} sx={{ height: 20 }} />
                  </Box>
                  <Tooltip title="Entregas procesadas / destinatarios">
                    <Box component="span" sx={{ textAlign: 'right' }}>
                      <Mono sx={{ color: 'text.secondary' }}>{deliveriesLabel(m)}</Mono>
                    </Box>
                  </Tooltip>
                </Box>
              ))
            )}
          </Box>
        </Box>
      </Box>

      <MessageDrawer
        id={selected}
        canEdit={canEdit}
        agents={agentName}
        onClose={() => openMessage(null)}
        onOpen={openMessage}
        onChanged={() => void load()}
        onError={setError}
      />
      {channelDialog && (
        <ChannelDialog
          channel={channelDialog === 'nuevo' ? null : channelDialog}
          agents={agents}
          onClose={() => setChannelDialog(null)}
          onSaved={() => {
            setChannelDialog(null);
            void load();
          }}
          onError={setError}
        />
      )}
      {sendOpen && (
        <SendDialog
          agents={agents}
          channels={channels}
          defaultChannel={scope.kind === 'canal' ? scope.slug : undefined}
          onClose={() => setSendOpen(false)}
          onSent={(m) => {
            setSendOpen(false);
            void load();
            openMessage(m.id);
          }}
          onError={setError}
        />
      )}
    </PageShell>
  );
}

function ScopeRow({
  active,
  label,
  hint,
  icons,
  dim,
  onClick,
}: {
  active: boolean;
  label: string;
  hint?: string;
  icons?: React.ReactNode;
  dim?: boolean;
  onClick: () => void;
}) {
  return (
    <Box
      onClick={onClick}
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 0.5,
        px: 1.5,
        py: 0.6,
        cursor: 'pointer',
        opacity: dim ? 0.55 : 1,
        borderLeft: `3px solid ${active ? colors.primary.main : 'transparent'}`,
        bgcolor: active ? colors.background.secondary : undefined,
        '&:hover': { bgcolor: colors.background.secondary },
      }}
    >
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography noWrap sx={{ fontSize: typeScale.caption, fontWeight: active ? 700 : 500 }}>
          {label}
        </Typography>
        {hint && (
          <Typography noWrap sx={{ fontSize: typeScale.micro, color: 'text.secondary' }}>
            {hint}
          </Typography>
        )}
      </Box>
      {icons}
    </Box>
  );
}

function MessageDrawer({
  id,
  canEdit,
  agents,
  onClose,
  onOpen,
  onChanged,
  onError,
}: {
  id: string | null;
  canEdit: boolean;
  agents: Map<string, BusAgent>;
  onClose: () => void;
  onOpen: (id: string) => void;
  onChanged: () => void;
  onError: (m: string) => void;
}) {
  const [m, setM] = useState<BusMessage | null>(null);
  const [thread, setThread] = useState<BusMessage[] | null>(null);
  const [threadTokens, setThreadTokens] = useState(0);
  const [editing, setEditing] = useState(false);
  const [body, setBody] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const msg = await busApi.message(id);
      setM(msg);
      const t = await busApi.thread(msg.hilo);
      setThread(t.mensajes);
      setThreadTokens(t.tokens);
    } catch (err) {
      onError(errorMessage(err, 'No se pudo abrir el mensaje.'));
    }
  }, [id, onError]);

  useEffect(() => {
    setM(null);
    setThread(null);
    setEditing(false);
    setNote('');
    void load();
  }, [load]);

  useEffect(() => {
    if (!id || !m || !['en_cola', 'entregando'].includes(m.estado)) return undefined;
    const t = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(t);
  }, [id, m, load]);

  const act = async (fn: () => Promise<BusMessage>) => {
    setBusy(true);
    try {
      setM(await fn());
      setEditing(false);
      setNote('');
      onChanged();
      void load();
    } catch (err) {
      onError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const st = m?.estado;
  const editable = st === 'pendiente_aprobacion' || st === 'retenido' || st === 'en_cola';
  return (
    <Drawer anchor="right" open={Boolean(id)} onClose={onClose} PaperProps={{ sx: { width: { xs: '100%', sm: 620 } } }}>
      {!m ? (
        <Box sx={{ p: 4, textAlign: 'center' }}>
          <CircularProgress size={22} />
        </Box>
      ) : (
        <Box sx={{ p: 2.5, display: 'flex', flexDirection: 'column', gap: 1.75 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Mono sx={{ fontSize: 14, fontWeight: 700 }}>{m.codigo}</Mono>
            <Chip size="small" color={BUS_STATUS[m.estado]?.color} label={BUS_STATUS[m.estado]?.label || m.estado} />
            <Chip size="small" variant="outlined" label={BUS_KIND_LABEL[m.tipo] || m.tipo} />
            {m.prioridad !== 'normal' && <Chip size="small" variant="outlined" label={`prioridad ${m.prioridad}`} />}
            <IconButton sx={{ ml: 'auto' }} onClick={onClose} aria-label="Cerrar">
              <CloseIcon />
            </IconButton>
          </Box>
          {m.retenido_por && <Alert severity="warning">Retenido: {m.retenido_por}</Alert>}
          <Box sx={{ display: 'grid', gridTemplateColumns: '110px 1fr', rowGap: 0.5, columnGap: 1.5, fontSize: typeScale.caption }}>
            <Typography variant="caption" color="text.secondary">De</Typography>
            <Typography variant="caption">
              {m.de.tipo === 'persona' ? '👤 ' : m.de.tipo === 'sistema' ? '⚙️ ' : `${agents.get(m.de.ref || '')?.icono || '🤖'} `}
              {m.de.nombre}
            </Typography>
            <Typography variant="caption" color="text.secondary">Para</Typography>
            <Typography variant="caption">{destLabel(m)}</Typography>
            <Typography variant="caption" color="text.secondary">Hilo</Typography>
            <Typography variant="caption">
              <Mono>{m.hilo}</Mono> · {thread?.length ?? '…'} mensajes · {threadTokens.toLocaleString('es-ES')} tokens · salto {m.saltos}
            </Typography>
            <Typography variant="caption" color="text.secondary">Creado</Typography>
            <Typography variant="caption">
              {m.creado ? new Date(m.creado).toLocaleString('es-ES') : '—'}
              {m.caduca && editable ? ` · caduca ${new Date(m.caduca).toLocaleDateString('es-ES')}` : ''}
            </Typography>
          </Box>

          {m.asunto && <Typography sx={{ fontWeight: 700 }}>{m.asunto}</Typography>}
          {editing ? (
            <TextField multiline minRows={5} value={body} onChange={(e) => setBody(e.target.value)} label="Mensaje" />
          ) : (
            <Box sx={{ p: 1.5, borderRadius: 1, bgcolor: colors.background.secondary }}>
              <Typography sx={{ fontSize: typeScale.body, whiteSpace: 'pre-wrap' }}>{m.cuerpo}</Typography>
            </Box>
          )}
          {m.datos && Object.keys(m.datos).length > 0 && (
            <Box component="pre" sx={{ m: 0, p: 1.25, fontSize: 11, bgcolor: colors.background.secondary, borderRadius: 1, overflow: 'auto', maxHeight: 180 }}>
              {JSON.stringify(m.datos, null, 2)}
            </Box>
          )}

          {canEdit && (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
              {!editing && (st === 'pendiente_aprobacion' || st === 'retenido' || st === 'en_cola' || st === 'error') && (
                <TextField size="small" placeholder="Nota de supervisión (opcional)" value={note} onChange={(e) => setNote(e.target.value)} />
              )}
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                {editing ? (
                  <>
                    <Button variant="contained" disabled={busy || !body.trim()} onClick={() => act(() => busApi.edit(m.id, { mensaje: body }))}>
                      Guardar cambios
                    </Button>
                    <Button onClick={() => setEditing(false)}>Cancelar edición</Button>
                  </>
                ) : (
                  <>
                    {st === 'pendiente_aprobacion' && (
                      <Button variant="contained" disabled={busy} onClick={() => act(() => busApi.action(m.id, 'aprobar', note))}>
                        Aprobar y entregar
                      </Button>
                    )}
                    {st === 'retenido' && (
                      <Button variant="contained" disabled={busy} onClick={() => act(() => busApi.action(m.id, 'liberar', note))}>
                        Liberar
                      </Button>
                    )}
                    {(st === 'en_cola' || st === 'pendiente_aprobacion') && (
                      <Button variant="outlined" disabled={busy} onClick={() => act(() => busApi.action(m.id, 'retener', note))}>
                        Retener
                      </Button>
                    )}
                    {editable && (
                      <Button
                        variant="outlined"
                        disabled={busy}
                        onClick={() => {
                          setBody(m.cuerpo || '');
                          setEditing(true);
                        }}
                      >
                        Editar
                      </Button>
                    )}
                    {(st === 'error' || st === 'caducado') && (
                      <Button variant="contained" disabled={busy} onClick={() => act(() => busApi.action(m.id, 'reintentar'))}>
                        Reintentar
                      </Button>
                    )}
                    {(editable || st === 'error') && (
                      <Button color="error" disabled={busy} onClick={() => act(() => busApi.action(m.id, 'cancelar', note))}>
                        Cancelar mensaje
                      </Button>
                    )}
                  </>
                )}
              </Box>
            </Box>
          )}

          <SectionLabel>Entregas</SectionLabel>
          {m.entregas.length === 0 ? (
            <Typography variant="caption" color="text.secondary">Sin destinatarios (nadie escuchaba el canal).</Typography>
          ) : (
            m.entregas.map((d) => (
              <Box key={d.agente} sx={{ border: `1px solid ${colors.border.subtle}`, borderRadius: 1, p: 1.25 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <Typography sx={{ fontSize: typeScale.caption, fontWeight: 700 }}>
                    {agents.get(d.agente)?.icono || '🤖'} {d.nombre || d.agente}
                  </Typography>
                  <Chip
                    size="small"
                    sx={{ height: 20 }}
                    color={d.estado === 'procesado' ? 'success' : d.estado === 'error' ? 'error' : 'default'}
                    label={d.estado === 'procesado' ? 'Procesado' : d.estado === 'error' ? 'Error' : st === 'entregando' ? 'Leyendo…' : 'Pendiente'}
                  />
                  {d.intentos ? <Mono sx={{ color: 'text.secondary' }}>{d.intentos} intento(s)</Mono> : null}
                  {d.sesion && (
                    <Button size="small" component={RouterLink} to={`/app/inbox/chats/${d.sesion}`} sx={{ ml: 'auto' }}>
                      Ver trabajo del agente
                    </Button>
                  )}
                </Box>
                {d.error && <Typography variant="caption" color="error" sx={{ display: 'block', mt: 0.5 }}>{d.error}</Typography>}
                {d.resultado && (
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5, whiteSpace: 'pre-wrap' }}>
                    {d.resultado.slice(0, 1200)}
                  </Typography>
                )}
              </Box>
            ))
          )}

          {thread && thread.length > 1 && (
            <>
              <SectionLabel>Hilo · {thread.length} mensajes</SectionLabel>
              {thread.map((t) => (
                <Box
                  key={t.id}
                  onClick={() => t.id !== m.id && onOpen(t.id)}
                  sx={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: t.de.tipo === 'persona' ? 'flex-end' : 'flex-start',
                    cursor: t.id !== m.id ? 'pointer' : 'default',
                  }}
                >
                  <Box
                    sx={{
                      maxWidth: '88%',
                      p: 1,
                      borderRadius: 1.5,
                      border: `1px solid ${t.id === m.id ? colors.primary.main : colors.border.subtle}`,
                      bgcolor: t.de.tipo === 'persona' ? colors.background.secondary : 'background.paper',
                    }}
                  >
                    <Mono sx={{ color: 'text.secondary' }}>
                      {t.codigo} · {t.de.nombre} → {destLabel(t)} · {BUS_STATUS[t.estado]?.label}
                    </Mono>
                    <Typography sx={{ fontSize: typeScale.caption, whiteSpace: 'pre-wrap', mt: 0.25 }}>
                      {(t.cuerpo || t.extracto).slice(0, 600)}
                    </Typography>
                  </Box>
                </Box>
              ))}
            </>
          )}

          <SectionLabel>Historial</SectionLabel>
          {(m.historial || []).map((h, i) => (
            <Box key={i} sx={{ display: 'flex', gap: 1, fontSize: typeScale.caption }}>
              <Mono sx={{ color: 'text.secondary', width: 120, flexShrink: 0 }}>
                {new Date(h.en).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })}
              </Mono>
              <Typography variant="caption">
                <strong>{h.accion}</strong> · {h.por}
                {h.nota ? ` · ${h.nota}` : ''}
              </Typography>
            </Box>
          ))}
        </Box>
      )}
    </Drawer>
  );
}

function ChannelDialog({
  channel,
  agents,
  onClose,
  onSaved,
  onError,
}: {
  channel: BusChannel | null;
  agents: BusAgent[];
  onClose: () => void;
  onSaved: () => void;
  onError: (m: string) => void;
}) {
  const [f, setF] = useState({
    nombre: channel?.nombre || '',
    descripcion: channel?.descripcion || '',
    suscriptores: channel?.suscriptores || [],
    requiere_aprobacion: channel?.requiere_aprobacion || false,
    pausado: channel?.pausado || false,
  });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      if (channel) await busApi.updateChannel(channel.slug, f);
      else await busApi.createChannel({ ...f });
      onSaved();
    } catch (err) {
      onError(errorMessage(err));
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!channel || !window.confirm(`¿Eliminar el canal #${channel.slug}?`)) return;
    try {
      await busApi.deleteChannel(channel.slug);
      onSaved();
    } catch (err) {
      onError(errorMessage(err));
    }
  };
  const options = agents.map((a) => a.slug);
  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>{channel ? `Canal #${channel.slug}` : 'Nuevo canal'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '8px !important' }}>
        <TextField size="small" label="Nombre" value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} />
        <TextField
          size="small"
          label="Para qué sirve"
          multiline
          minRows={2}
          value={f.descripcion}
          onChange={(e) => setF({ ...f, descripcion: e.target.value })}
        />
        <Autocomplete
          multiple
          options={options}
          value={f.suscriptores}
          onChange={(_, v) => setF({ ...f, suscriptores: v })}
          getOptionLabel={(s) => {
            const a = agents.find((x) => x.slug === s);
            return a ? `${a.icono || '🤖'} ${a.nombre}` : s;
          }}
          renderInput={(p) => <TextField {...p} size="small" label="Agentes a la escucha" />}
        />
        <FormControlLabel
          control={<Switch checked={f.requiere_aprobacion} onChange={(_, v) => setF({ ...f, requiere_aprobacion: v })} />}
          label="Cada mensaje necesita la aprobación de una persona"
        />
        {channel && (
          <FormControlLabel
            control={<Switch checked={f.pausado} onChange={(_, v) => setF({ ...f, pausado: v })} />}
            label="Pausado (los mensajes esperan en cola)"
          />
        )}
      </DialogContent>
      <DialogActions>
        {channel && (
          <Button color="error" onClick={remove} sx={{ mr: 'auto' }}>
            Eliminar
          </Button>
        )}
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || f.nombre.trim().length < 2}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SendDialog({
  agents,
  channels,
  defaultChannel,
  onClose,
  onSent,
  onError,
}: {
  agents: BusAgent[];
  channels: BusChannel[];
  defaultChannel?: string;
  onClose: () => void;
  onSent: (m: BusMessage) => void;
  onError: (m: string) => void;
}) {
  const [to, setTo] = useState(defaultChannel ? `#${defaultChannel}` : '');
  const [f, setF] = useState({ tipo: 'instruccion', prioridad: 'normal', asunto: '', mensaje: '' });
  const [busy, setBusy] = useState(false);
  const send = async () => {
    setBusy(true);
    try {
      const isChannel = to.startsWith('#');
      onSent(
        await busApi.send({
          destino: isChannel ? undefined : to,
          canal: isChannel ? to.slice(1) : undefined,
          mensaje: f.mensaje,
          tipo: f.tipo,
          prioridad: f.prioridad,
          asunto: f.asunto || undefined,
        }),
      );
    } catch (err) {
      onError(errorMessage(err));
      setBusy(false);
    }
  };
  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Enviar mensaje al bus</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '8px !important' }}>
        <TextField select size="small" label="Para" value={to} onChange={(e) => setTo(e.target.value)}>
          <MenuItem disabled sx={{ fontSize: 12, opacity: 0.7 }}>
            Agentes
          </MenuItem>
          {agents
            .filter((a) => a.activo)
            .map((a) => (
              <MenuItem key={a.slug} value={a.slug}>
                {a.icono || '🤖'} {a.nombre}
              </MenuItem>
            ))}
          <MenuItem disabled sx={{ fontSize: 12, opacity: 0.7 }}>
            Canales
          </MenuItem>
          {channels.map((c) => (
            <MenuItem key={c.slug} value={`#${c.slug}`}>
              #{c.slug} · {c.nombre}
            </MenuItem>
          ))}
        </TextField>
        <Box sx={{ display: 'flex', gap: 2 }}>
          <TextField select size="small" label="Tipo" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })} sx={{ flex: 1 }}>
            {Object.entries(BUS_KIND_LABEL).map(([k, v]) => (
              <MenuItem key={k} value={k}>
                {v}
              </MenuItem>
            ))}
          </TextField>
          <TextField select size="small" label="Prioridad" value={f.prioridad} onChange={(e) => setF({ ...f, prioridad: e.target.value })} sx={{ flex: 1 }}>
            {['baja', 'normal', 'alta'].map((p) => (
              <MenuItem key={p} value={p}>
                {p}
              </MenuItem>
            ))}
          </TextField>
        </Box>
        <TextField size="small" label="Asunto (opcional)" value={f.asunto} onChange={(e) => setF({ ...f, asunto: e.target.value })} />
        <TextField label="Mensaje" multiline minRows={4} value={f.mensaje} onChange={(e) => setF({ ...f, mensaje: e.target.value })} />
        <Typography variant="caption" color="text.secondary">
          El agente lo atenderá en su siguiente turno. Su contestación te llegará a la bandeja de Mi inbox.
        </Typography>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={send} disabled={busy || !to || !f.mensaje.trim()}>
          Enviar
        </Button>
      </DialogActions>
    </Dialog>
  );
}
