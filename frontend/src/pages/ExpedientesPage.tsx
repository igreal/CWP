import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Collapse,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Paper,
  Switch,
  Tab,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
import { PageHeader, PageShell } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import {
  CASE_STATUS,
  CaseDestination,
  CaseInfo,
  CaseStepInfo,
  ReviewMetric,
  STEP_STATUS,
  casesApi,
} from '../services/platformApi';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';
import { apiService } from '../services/api';

function when(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function StatusChip({ map, value }: { map: typeof CASE_STATUS; value: string }) {
  const s = map[value] || { label: value, color: 'default' as const };
  return <Chip size="small" color={s.color} label={s.label} />;
}

function useDestinations() {
  const [dests, setDests] = useState<CaseDestination[]>([]);
  useEffect(() => {
    casesApi.destinations().then(setDests).catch(() => setDests([]));
  }, []);
  return dests;
}

function DestinationSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const dests = useDestinations();
  const agents = dests.filter((d) => d.tipo === 'agente');
  const puestos = dests.filter((d) => d.tipo === 'puesto');
  return (
    <TextField select size="small" label="Encargar a" value={value} onChange={(e) => onChange(e.target.value)} fullWidth>
      <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>
        Agentes
      </MenuItem>
      {agents.map((d) => (
        <MenuItem key={`a-${d.ref}`} value={d.codigo} sx={{ pl: 4 }}>
          {d.nombre}
        </MenuItem>
      ))}
      <MenuItem disabled sx={{ fontSize: 12, opacity: 0.8 }}>
        Puestos humanos
      </MenuItem>
      {puestos.map((d) => (
        <MenuItem key={`p-${d.ref}`} value={d.codigo} sx={{ pl: 4 }}>
          {d.codigo} · {d.nombre}
          {d.personas && d.personas.length ? ` (${d.personas.join(', ')})` : ''}
        </MenuItem>
      ))}
    </TextField>
  );
}

export function ExpedientesPage() {
  const { caseId } = useParams<{ caseId: string }>();
  return caseId ? <CaseDetail id={caseId} /> : <CaseList />;
}

// ─────────────────────────── lista ───────────────────────────

function CaseList() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<'bandeja' | 'abiertos' | 'cerrados' | 'sombra'>('bandeja');
  const [cases, setCases] = useState<CaseInfo[] | null>(null);
  const [queue, setQueue] = useState<CaseStepInfo[] | null>(null);
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);

  const reload = useCallback(() => {
    casesApi.queue().then(setQueue).catch((e) => setError(errorMessage(e)));
    if (tab === 'abiertos' || tab === 'cerrados') casesApi.list(tab).then(setCases).catch((e) => setError(errorMessage(e)));
  }, [tab]);

  useEffect(() => {
    setCases(null);
    reload();
    const id = window.setInterval(reload, 15000);
    return () => window.clearInterval(id);
  }, [reload]);

  return (
    <PageShell>
      <PageHeader
        eyebrow="Mi trabajo"
        title="Expedientes"
        subtitle="Trabajo que se reparten agentes y personas. Cada encargo, resultado y revisión queda en la línea de tiempo del expediente."
        actions={
          <Button variant="contained" onClick={() => setCreating(true)}>
            Nuevo expediente
          </Button>
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="bandeja" label={`Pendiente de mí${queue ? ` · ${queue.length}` : ''}`} />
        <Tab value="abiertos" label="Abiertos" />
        <Tab value="cerrados" label="Cerrados" />
        <Tab value="sombra" label="Supervisión en sombra" />
      </Tabs>

      {tab === 'sombra' ? (
        <ShadowMetrics />
      ) : tab === 'bandeja' ? (
        !queue ? (
          <CircularProgress />
        ) : queue.length === 0 ? (
          <Alert severity="success">No tienes nada pendiente: ni revisiones ni encargos a tu puesto.</Alert>
        ) : (
          queue.map((s) => (
            <Paper
              key={s.id}
              variant="outlined"
              sx={{ p: 2, mb: 1.5, cursor: 'pointer', '&:hover': { borderColor: 'text.secondary' } }}
              onClick={() => navigate(`/app/expedientes/${s.expediente}`)}
            >
              <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                <Chip size="small" color={s.accion === 'revisar' ? 'warning' : 'info'} label={s.accion === 'revisar' ? 'Revisar resultado' : 'Encargo para ti'} />
                <Typography variant="caption" color="text.secondary">
                  {s.codigo}
                </Typography>
                <Typography fontWeight={600}>{s.titulo}</Typography>
              </Box>
              <Typography variant="body2" sx={{ mt: 1, color: 'text.primary' }}>
                {s.accion === 'revisar' ? `${s.asignado}: ${(s.resultado || '').slice(0, 220)}` : s.encargo}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                Pedido por {s.pedido_por || '—'} · {when(s.creado)}
              </Typography>
            </Paper>
          ))
        )
      ) : !cases ? (
        <CircularProgress />
      ) : cases.length === 0 ? (
        <Alert severity="info">No hay expedientes {tab === 'abiertos' ? 'abiertos' : 'cerrados'}.</Alert>
      ) : (
        <Paper variant="outlined">
          {cases.map((c) => (
            <Box
              key={c.id}
              onClick={() => navigate(`/app/expedientes/${c.id}`)}
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: '1fr', md: '140px 1fr 200px 170px 120px' },
                gap: 2,
                alignItems: 'center',
                px: 2,
                py: 1.5,
                cursor: 'pointer',
                borderBottom: 1,
                borderColor: 'divider',
                '&:last-of-type': { borderBottom: 0 },
                '&:hover': { bgcolor: 'action.hover' },
              }}
            >
              <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>
                {c.codigo}
              </Typography>
              <Box sx={{ minWidth: 0 }}>
                <Typography variant="body2" sx={{ color: 'text.primary' }} noWrap>
                  {c.titulo}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {c.responsable || 'Sin responsable'} · origen {c.origen}
                </Typography>
              </Box>
              <Box>
                <StatusChip map={CASE_STATUS} value={c.estado} />
              </Box>
              <Typography variant="caption" color="text.secondary">
                {c.pasos_abiertos} de {c.pasos_total} encargos abiertos
                {c.en_revision ? ` · ${c.en_revision} en revisión` : ''}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {when(c.actualizado)}
              </Typography>
            </Box>
          ))}
        </Paper>
      )}
      {creating && (
        <NewCaseDialog
          onClose={() => setCreating(false)}
          onCreated={(c) => {
            setCreating(false);
            navigate(`/app/expedientes/${c.id}`);
          }}
          onError={setError}
        />
      )}
    </PageShell>
  );
}

function NewCaseDialog({ onClose, onCreated, onError }: { onClose: () => void; onCreated: (c: CaseInfo) => void; onError: (m: string) => void }) {
  const [f, setF] = useState({ titulo: '', descripcion: '', destino: '', encargo: '', entregable: '', prioridad: 'normal' });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      onCreated(await casesApi.create({ ...f, descripcion: f.descripcion || undefined, entregable: f.entregable || undefined }));
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };
  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nuevo expediente</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <TextField size="small" label="Título" value={f.titulo} onChange={(e) => setF({ ...f, titulo: e.target.value })} />
        <TextField size="small" label="Contexto (opcional)" value={f.descripcion} onChange={(e) => setF({ ...f, descripcion: e.target.value })} multiline minRows={2} />
        <DestinationSelect value={f.destino} onChange={(v) => setF({ ...f, destino: v })} />
        <TextField size="small" label="Qué hay que hacer" value={f.encargo} onChange={(e) => setF({ ...f, encargo: e.target.value })} multiline minRows={3} />
        <TextField size="small" label="Qué debe entregar" value={f.entregable} onChange={(e) => setF({ ...f, entregable: e.target.value })} />
        <TextField select size="small" label="Prioridad" value={f.prioridad} onChange={(e) => setF({ ...f, prioridad: e.target.value })}>
          {['baja', 'normal', 'alta', 'urgente'].map((p) => (
            <MenuItem key={p} value={p}>
              {p}
            </MenuItem>
          ))}
        </TextField>
        <Typography variant="caption" color="text.secondary">
          Serás el responsable. Si lo encargas a un agente, su resultado pasará por la revisión de la persona que lo supervisa.
        </Typography>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || f.titulo.trim().length < 3 || !f.destino || f.encargo.trim().length < 3}>
          {busy ? 'Creando…' : 'Crear y encargar'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── detalle ───────────────────────────

function CaseDetail({ id }: { id: string }) {
  const { user } = useAuth();
  const [c, setC] = useState<CaseInfo | null>(null);
  const [error, setError] = useState('');
  const [queueIds, setQueueIds] = useState<Set<string>>(new Set());
  const [delegateFrom, setDelegateFrom] = useState<CaseStepInfo | null | 'raiz'>(null);
  const [completing, setCompleting] = useState<CaseStepInfo | null>(null);
  const [reviewing, setReviewing] = useState<CaseStepInfo | null>(null);
  const [closing, setClosing] = useState(false);
  const [comment, setComment] = useState('');

  const reload = useCallback(() => {
    casesApi.get(id).then(setC).catch((e) => setError(errorMessage(e, 'No se pudo cargar el expediente.')));
    casesApi.queue().then((q) => setQueueIds(new Set(q.map((s) => s.id)))).catch(() => undefined);
  }, [id]);

  useEffect(() => {
    reload();
    const t = window.setInterval(reload, 8000);
    return () => window.clearInterval(t);
  }, [reload]);

  const ordered = useMemo(() => {
    const steps = c?.pasos || [];
    const kids = new Map<string | null, CaseStepInfo[]>();
    steps.forEach((s) => kids.set(s.padre, [...(kids.get(s.padre) || []), s]));
    const out: CaseStepInfo[] = [];
    const walk = (p: string | null) => (kids.get(p) || []).forEach((s) => {
      out.push(s);
      walk(s.id);
    });
    walk(null);
    return out;
  }, [c]);

  const act = async (fn: () => Promise<CaseInfo>) => {
    try {
      setC(await fn());
      reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  if (!c) {
    return (
      <PageShell>
        {error ? <Alert severity="error">{error}</Alert> : <CircularProgress />}
      </PageShell>
    );
  }
  const closed = c.estado === 'resuelto' || c.estado === 'cancelado';
  const isOwner = user?.id === c.responsable_id || Boolean(user?.is_platform_admin);

  return (
    <PageShell>
      <Button component={RouterLink} to="/app/expedientes" startIcon={<ArrowBackIcon />} size="small" sx={{ mb: 1 }}>
        Expedientes
      </Button>
      <PageHeader
        eyebrow={c.codigo}
        title={c.titulo}
        subtitle={
          <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
            <StatusChip map={CASE_STATUS} value={c.estado} />
            <Typography variant="body2" color="text.secondary">
              Responsable: {c.responsable || '—'} · prioridad {c.prioridad} · IA {c.tokens.toLocaleString('es-ES')}
              {c.presupuesto ? ` / ${c.presupuesto.toLocaleString('es-ES')}` : ''} tokens
            </Typography>
          </Box>
        }
        actions={
          !closed ? (
            <Box sx={{ display: 'flex', gap: 1 }}>
              <Button variant="outlined" onClick={() => setDelegateFrom('raiz')}>
                Añadir encargo
              </Button>
              {isOwner && (
                <Button variant="contained" onClick={() => setClosing(true)}>
                  Cerrar
                </Button>
              )}
            </Box>
          ) : undefined
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {c.descripcion && (
        <Typography variant="body2" sx={{ mb: 2, color: 'text.primary', whiteSpace: 'pre-wrap' }}>
          {c.descripcion}
        </Typography>
      )}
      {c.resultado && (
        <Alert severity={c.estado === 'resuelto' ? 'success' : 'info'} sx={{ mb: 2, whiteSpace: 'pre-wrap' }}>
          {c.resultado}
        </Alert>
      )}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '1.6fr 1fr' }, gap: 3, alignItems: 'start' }}>
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Encargos
          </Typography>
          {ordered.map((s) => (
            <StepCard
              key={s.id}
              s={s}
              mine={queueIds.has(s.id)}
              closed={closed}
              onReview={() => setReviewing(s)}
              onComplete={() => setCompleting(s)}
              onDelegate={() => setDelegateFrom(s)}
            />
          ))}
        </Box>
        <Paper variant="outlined" sx={{ p: 2 }}>
          <Typography variant="subtitle2" sx={{ mb: 1.5 }}>
            Línea de tiempo
          </Typography>
          {(c.eventos || []).map((e) => (
            <Box key={e.id} sx={{ display: 'grid', gridTemplateColumns: '14px 1fr', gap: 1.5, pb: 1.5 }}>
              <Box sx={{ mt: '7px', width: 8, height: 8, borderRadius: '50%', bgcolor: e.actor_tipo === 'agente' ? 'info.main' : e.actor_tipo === 'persona' ? 'text.primary' : 'text.disabled' }} />
              <Box sx={{ minWidth: 0 }}>
                <Typography variant="caption" color="text.secondary">
                  {when(e.fecha)} · {e.actor} · {e.tipo}
                </Typography>
                {e.texto && (
                  <Typography variant="body2" sx={{ color: 'text.primary', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                    {e.texto.length > 400 ? `${e.texto.slice(0, 400)}…` : e.texto}
                  </Typography>
                )}
              </Box>
            </Box>
          ))}
          {!closed && (
            <Box sx={{ display: 'flex', gap: 1, mt: 1 }}>
              <TextField size="small" fullWidth placeholder="Añadir comentario" value={comment} onChange={(e) => setComment(e.target.value)} />
              <Button
                disabled={!comment.trim()}
                onClick={() =>
                  act(async () => {
                    const r = await casesApi.comment(c.id, comment);
                    setComment('');
                    return r;
                  })
                }
              >
                Enviar
              </Button>
            </Box>
          )}
        </Paper>
      </Box>

      {delegateFrom && (
        <DelegateDialog
          parent={delegateFrom === 'raiz' ? null : delegateFrom}
          onClose={() => setDelegateFrom(null)}
          onSave={(p) => {
            setDelegateFrom(null);
            act(() => casesApi.addStep(c.id, { ...p, padre: delegateFrom === 'raiz' ? null : delegateFrom.id }));
          }}
        />
      )}
      {completing && (
        <TextDialog
          title={`Completar: ${completing.encargo.slice(0, 60)}`}
          label="Resultado"
          confirm="Marcar como hecho"
          secondary="No se puede hacer"
          onClose={() => setCompleting(null)}
          onConfirm={(t, ok) => {
            const s = completing;
            setCompleting(null);
            act(() => casesApi.complete(s.id, t, ok));
          }}
        />
      )}
      {reviewing && <ReviewDialog step={reviewing} onClose={() => setReviewing(null)} onDone={(fn) => { setReviewing(null); act(fn); }} />}
      {closing && (
        <TextDialog
          title="Cerrar expediente"
          label="Resultado final (opcional)"
          confirm="Cerrar como resuelto"
          secondary="Cancelar expediente"
          optional
          onClose={() => setClosing(false)}
          onConfirm={(t, ok) => {
            setClosing(false);
            act(() => casesApi.close(c.id, t || undefined, !ok));
          }}
        />
      )}
    </PageShell>
  );
}

function StepCard({
  s,
  mine,
  closed,
  onReview,
  onComplete,
  onDelegate,
}: {
  s: CaseStepInfo;
  mine: boolean;
  closed: boolean;
  onReview: () => void;
  onComplete: () => void;
  onDelegate: () => void;
}) {
  const [open, setOpen] = useState(s.estado === 'en_revision');
  const Icon = s.tipo === 'agente' ? SmartToyOutlinedIcon : PersonOutlineIcon;
  return (
    <Paper variant="outlined" sx={{ p: 2, mb: 1.5, ml: { xs: s.nivel * 2, md: s.nivel * 4 }, borderColor: mine ? 'warning.main' : undefined }}>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Icon fontSize="small" />
        <Typography fontWeight={600} sx={{ color: 'text.primary' }}>
          {s.asignado}
        </Typography>
        <StatusChip map={STEP_STATUS} value={s.estado} />
        {s.revision && s.tipo === 'agente' && (
          <Tooltip title="Su resultado lo revisa la persona que supervisa al agente">
            <Chip size="small" variant="outlined" label="con revisión" />
          </Tooltip>
        )}
        <Box sx={{ flex: 1 }} />
        <Typography variant="caption" color="text.secondary">
          pedido por {s.pedido_por || '—'} · {when(s.creado)}
        </Typography>
      </Box>
      <Typography variant="body2" sx={{ mt: 1, color: 'text.primary', whiteSpace: 'pre-wrap' }}>
        {s.encargo}
      </Typography>
      {s.entregable && (
        <Typography variant="caption" color="text.secondary" component="div">
          Entregable: {s.entregable}
        </Typography>
      )}
      {(s.resultado || s.error) && (
        <>
          <Button size="small" onClick={() => setOpen(!open)} sx={{ mt: 1, px: 0 }}>
            {open ? 'Ocultar resultado' : 'Ver resultado'}
          </Button>
          <Collapse in={open}>
            {s.resultado && (
              <Box sx={{ mt: 1, p: 1.5, borderRadius: 1, bgcolor: 'action.hover', whiteSpace: 'pre-wrap' }}>
                <Typography variant="body2" sx={{ color: 'text.primary' }}>
                  {s.resultado}
                </Typography>
              </Box>
            )}
            {s.error && (
              <Typography variant="caption" color="error" component="div" sx={{ mt: 1 }}>
                {s.error}
              </Typography>
            )}
            {s.nota && (
              <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 1 }}>
                Nota de revisión ({s.decision}): {s.nota}
              </Typography>
            )}
          </Collapse>
        </>
      )}
      <Box sx={{ display: 'flex', gap: 1, mt: 1.5, flexWrap: 'wrap' }}>
        {s.estado === 'en_revision' && mine && (
          <Button size="small" variant="contained" onClick={onReview}>
            Revisar
          </Button>
        )}
        {s.estado === 'pendiente' && s.tipo === 'persona' && mine && !closed && (
          <>
            <Button size="small" variant="contained" onClick={onComplete}>
              Completar
            </Button>
            <Button size="small" variant="outlined" onClick={onDelegate}>
              Delegar una parte
            </Button>
          </>
        )}
        {s.consulta && (
          <Button size="small" component={RouterLink} to={`/app/inbox/chats/${s.consulta}`}>
            Ver trabajo del agente
          </Button>
        )}
      </Box>
    </Paper>
  );
}

function DelegateDialog({
  parent,
  onClose,
  onSave,
}: {
  parent: CaseStepInfo | null;
  onClose: () => void;
  onSave: (p: { destino: string; encargo: string; entregable?: string }) => void;
}) {
  const [f, setF] = useState({ destino: '', encargo: '', entregable: '' });
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{parent ? 'Delegar una parte' : 'Añadir encargo'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <DestinationSelect value={f.destino} onChange={(v) => setF({ ...f, destino: v })} />
        <TextField size="small" label="Qué hay que hacer" value={f.encargo} onChange={(e) => setF({ ...f, encargo: e.target.value })} multiline minRows={3} />
        <TextField size="small" label="Qué debe entregar" value={f.entregable} onChange={(e) => setF({ ...f, entregable: e.target.value })} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button
          variant="contained"
          disabled={!f.destino || f.encargo.trim().length < 3}
          onClick={() => onSave({ destino: f.destino, encargo: f.encargo, entregable: f.entregable || undefined })}
        >
          Encargar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function TextDialog({
  title,
  label,
  confirm,
  secondary,
  optional,
  onClose,
  onConfirm,
}: {
  title: string;
  label: string;
  confirm: string;
  secondary: string;
  optional?: boolean;
  onClose: () => void;
  onConfirm: (text: string, ok: boolean) => void;
}) {
  const [t, setT] = useState('');
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{title}</DialogTitle>
      <DialogContent sx={{ pt: '12px !important' }}>
        <TextField fullWidth multiline minRows={4} size="small" label={label} value={t} onChange={(e) => setT(e.target.value)} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Volver</Button>
        <Button color="error" disabled={!optional && !t.trim()} onClick={() => onConfirm(t, false)}>
          {secondary}
        </Button>
        <Button variant="contained" disabled={!optional && !t.trim()} onClick={() => onConfirm(t, true)}>
          {confirm}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function ReviewDialog({ step, onClose, onDone }: { step: CaseStepInfo; onClose: () => void; onDone: (fn: () => Promise<CaseInfo>) => void }) {
  const [mode, setMode] = useState<'ver' | 'corregir' | 'devolver'>('ver');
  const [text, setText] = useState(step.resultado || '');
  const [note, setNote] = useState('');
  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>Revisar el trabajo de {step.asignado}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <Typography variant="body2" color="text.secondary">
          Encargo: {step.encargo}
        </Typography>
        {mode === 'ver' && (
          <Box sx={{ p: 2, borderRadius: 1, bgcolor: 'action.hover', whiteSpace: 'pre-wrap', maxHeight: 360, overflow: 'auto' }}>
            <Typography variant="body2" sx={{ color: 'text.primary' }}>
              {step.resultado}
            </Typography>
          </Box>
        )}
        {mode === 'corregir' && (
          <TextField multiline minRows={8} label="Resultado corregido" value={text} onChange={(e) => setText(e.target.value)} />
        )}
        {mode === 'devolver' && (
          <TextField multiline minRows={3} label="Qué debe corregir el agente" value={note} onChange={(e) => setNote(e.target.value)} />
        )}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap', gap: 1 }}>
        <Button onClick={onClose}>Volver</Button>
        {mode === 'ver' ? (
          <>
            <Button color="error" onClick={() => onDone(() => casesApi.review(step.id, 'rechazado'))}>
              Rechazar
            </Button>
            <Button onClick={() => setMode('devolver')}>Devolver con indicaciones</Button>
            <Button onClick={() => setMode('corregir')}>Corregir yo</Button>
            <Button variant="contained" onClick={() => onDone(() => casesApi.review(step.id, 'aprobado'))}>
              Aprobar
            </Button>
          </>
        ) : mode === 'corregir' ? (
          <Button variant="contained" disabled={!text.trim()} onClick={() => onDone(() => casesApi.review(step.id, 'corregido', undefined, text))}>
            Guardar corrección
          </Button>
        ) : (
          <Button variant="contained" disabled={!note.trim()} onClick={() => onDone(() => casesApi.review(step.id, 'devuelto', note))}>
            Devolver al agente
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}

function ShadowMetrics() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('agentes', user, access);
  const [rows, setRows] = useState<ReviewMetric[] | null>(null);
  const load = useCallback(() => {
    casesApi.metrics().then(setRows).catch(() => setRows([]));
  }, []);
  useEffect(load, [load]);
  const setMode = async (slug: string, autonomo: boolean) => {
    await apiService.updateAgent(slug, { trigger_config: { orquestacion: { revision: autonomo ? 'nunca' : 'siempre' } } });
    load();
  };
  if (!rows) return <CircularProgress />;
  if (rows.length === 0) {
    return <Alert severity="info">Aún no hay resultados de agentes revisados. Cada aprobación, corrección o devolución cuenta aquí.</Alert>;
  }
  return (
    <>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Cómo aceptan las personas el trabajo de cada agente en los últimos 90 días. Con una aceptación alta y sostenida,
        el agente puede pasar a trabajar sin revisión con el interruptor de su fila.
      </Typography>
      <Paper variant="outlined">
        {rows.map((r) => {
          const pct = r.aceptacion == null ? null : Math.round(r.aceptacion * 100);
          return (
            <Box
              key={r.agente}
              sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 220px 320px 170px' }, gap: 2, alignItems: 'center', px: 2, py: 1.5, borderBottom: 1, borderColor: 'divider', '&:last-of-type': { borderBottom: 0 } }}
            >
              <Typography sx={{ color: 'text.primary' }}>{r.agente}</Typography>
              <Box>
                <Box sx={{ height: 8, borderRadius: 4, bgcolor: 'action.hover', overflow: 'hidden' }}>
                  <Box sx={{ height: '100%', width: `${pct ?? 0}%`, bgcolor: (pct ?? 0) >= 90 ? 'success.main' : (pct ?? 0) >= 70 ? 'warning.main' : 'error.main' }} />
                </Box>
                <Typography variant="caption" color="text.secondary">
                  {pct == null ? '—' : `${pct} % aceptado sin cambios`}
                </Typography>
              </Box>
              <Typography variant="caption" color="text.secondary">
                {r.revisados} revisados · {r.aprobados} aprobados · {r.corregidos} corregidos · {r.devueltos} devueltos · {r.rechazados} rechazados
              </Typography>
              <Tooltip title="Sin revisión, sus resultados pasan directamente a quien los pidió. Lo que tenga efecto externo sigue necesitando aprobación.">
                <FormControlLabel
                  control={<Switch size="small" checked={r.revision === 'nunca'} disabled={!canEdit || !r.slug} onChange={(e) => r.slug && setMode(r.slug, e.target.checked)} />}
                  label={<Typography variant="caption">Sin revisión</Typography>}
                />
              </Tooltip>
            </Box>
          );
        })}
      </Paper>
    </>
  );
}
