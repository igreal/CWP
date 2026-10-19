import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  MenuItem,
  Paper,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import PlayArrowOutlinedIcon from '@mui/icons-material/PlayArrowOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { PageHeader, PageShell } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import { apiService } from '../services/api';
import { ScheduledTask, scheduledApi } from '../services/platformApi';
import type { AgentBrief } from '../types/platform';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';

const PRESETS: { label: string; cron: string }[] = [
  { label: 'Laborables a las 8:30', cron: '30 8 * * 1-5' },
  { label: 'Laborables a las 16:30', cron: '30 16 * * 1-5' },
  { label: 'Todos los días a las 9:00', cron: '0 9 * * *' },
  { label: 'Los lunes a las 8:00', cron: '0 8 * * 1' },
  { label: 'El día 1 de cada mes a las 9:00', cron: '0 9 1 * *' },
];

const ESTADO: Record<string, { label: string; color: 'default' | 'success' | 'error' | 'info' | 'warning' }> = {
  ok: { label: 'Completada', color: 'success' },
  lanzada: { label: 'En curso', color: 'info' },
  error: { label: 'Error', color: 'error' },
  omitida: { label: 'Omitida', color: 'warning' },
  activada: { label: 'Esperando', color: 'default' },
};

function fecha(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-ES', { weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

export function ProgramadasPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('agentes', user, access);
  const [tasks, setTasks] = useState<ScheduledTask[] | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [editing, setEditing] = useState<ScheduledTask | 'nueva' | null>(null);

  const reload = useCallback(() => {
    scheduledApi.list().then(setTasks).catch((e) => setError(errorMessage(e, 'No se pudieron cargar las tareas.')));
  }, []);

  useEffect(() => {
    reload();
    const id = window.setInterval(reload, 30000);
    return () => window.clearInterval(id);
  }, [reload]);

  const grouped = useMemo(() => {
    const g = new Map<string, ScheduledTask[]>();
    (tasks || []).forEach((t) => g.set(t.agente, [...(g.get(t.agente) || []), t]));
    return [...g.entries()];
  }, [tasks]);

  const activas = (tasks || []).filter((t) => t.activa).length;

  const toggle = async (t: ScheduledTask, activa: boolean) => {
    try {
      const upd = await scheduledApi.update(t, { activa });
      setTasks((prev) => (prev || []).map((x) => (x.agente === t.agente && x.id === t.id ? upd : x)));
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const runNow = async (t: ScheduledTask) => {
    try {
      const r = await scheduledApi.runNow(t);
      setNotice(r.mensaje);
      setTimeout(reload, 1500);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const remove = async (t: ScheduledTask) => {
    if (!window.confirm(`¿Borrar la tarea «${t.tarea.slice(0, 60)}»?`)) return;
    try {
      await scheduledApi.remove(t);
      reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <PageShell>
      <PageHeader
        eyebrow="Supervisión"
        title="Tareas programadas"
        subtitle="Trabajo periódico de los agentes. Cada ejecución abre una consulta en el inbox del responsable del agente; lo que tenga efecto externo queda pendiente de aprobación."
        actions={
          canEdit ? (
            <Button variant="contained" onClick={() => setEditing('nueva')}>
              Nueva tarea
            </Button>
          ) : undefined
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')} sx={{ mb: 2 }}>
          {notice}
        </Alert>
      )}
      {!tasks ? (
        <CircularProgress />
      ) : tasks.length === 0 ? (
        <Alert severity="info">Ningún agente tiene tareas programadas todavía.</Alert>
      ) : (
        <>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {activas} de {tasks.length} tareas activas. Hora de Madrid. Empieza activando pocas y revisa los resultados en el inbox.
          </Typography>
          {grouped.map(([slug, list]) => (
            <Paper key={slug} variant="outlined" sx={{ mb: 2 }}>
              <Box sx={{ px: 2, py: 1.5, display: 'flex', alignItems: 'center', gap: 1, borderBottom: 1, borderColor: 'divider' }}>
                <Typography fontWeight={600}>{list[0].agente_nombre}</Typography>
                {!list[0].agente_activo && <Chip size="small" color="warning" label="Agente detenido: no se ejecuta" />}
              </Box>
              {list.map((t) => {
                const est = t.estado && !(t.estado === 'activada' && !t.activa) ? ESTADO[t.estado] : undefined;
                return (
                  <Box
                    key={t.id}
                    sx={{
                      display: 'grid',
                      gridTemplateColumns: { xs: '1fr', md: '56px 1fr 220px 200px 120px' },
                      gap: 2,
                      alignItems: 'center',
                      px: 2,
                      py: 1.5,
                      borderBottom: 1,
                      borderColor: 'divider',
                      '&:last-of-type': { borderBottom: 0 },
                    }}
                  >
                    <Tooltip title={t.activa ? 'Desactivar' : 'Activar'}>
                      <span>
                        <Switch checked={t.activa} disabled={!canEdit} onChange={(e) => toggle(t, e.target.checked)} />
                      </span>
                    </Tooltip>
                    <Box sx={{ minWidth: 0 }}>
                      <Typography variant="body2" sx={{ color: 'text.primary' }}>
                        {t.tarea}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {t.cuando} · {t.id}
                      </Typography>
                    </Box>
                    <Box>
                      <Typography variant="caption" color="text.secondary" component="div">
                        Próxima
                      </Typography>
                      <Typography variant="body2">{t.activa ? fecha(t.proxima) : 'Desactivada'}</Typography>
                    </Box>
                    <Box>
                      <Typography variant="caption" color="text.secondary" component="div">
                        Última
                      </Typography>
                      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                        <Typography variant="body2">{fecha(t.ultima)}</Typography>
                        {est && (
                          <Tooltip title={t.error || ''}>
                            <Chip size="small" color={est.color} label={est.label} />
                          </Tooltip>
                        )}
                        {t.consulta && (
                          <Button size="small" component={RouterLink} to={`/app/inbox/chats/${t.consulta}`}>
                            Ver
                          </Button>
                        )}
                      </Box>
                    </Box>
                    {canEdit && (
                      <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <Tooltip title="Ejecutar ahora">
                          <span>
                            <IconButton size="small" onClick={() => runNow(t)} disabled={!t.agente_activo}>
                              <PlayArrowOutlinedIcon fontSize="small" />
                            </IconButton>
                          </span>
                        </Tooltip>
                        <Tooltip title="Editar">
                          <IconButton size="small" onClick={() => setEditing(t)}>
                            <EditOutlinedIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="Borrar">
                          <IconButton size="small" onClick={() => remove(t)}>
                            <DeleteOutlineIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </Box>
                    )}
                  </Box>
                );
              })}
            </Paper>
          ))}
        </>
      )}
      {editing && (
        <TaskDialog
          task={editing === 'nueva' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
          onError={setError}
        />
      )}
    </PageShell>
  );
}

function TaskDialog({
  task,
  onClose,
  onSaved,
  onError,
}: {
  task: ScheduledTask | null;
  onClose: () => void;
  onSaved: () => void;
  onError: (m: string) => void;
}) {
  const [agents, setAgents] = useState<AgentBrief[]>([]);
  const [agente, setAgente] = useState(task?.agente || '');
  const [cron, setCron] = useState(task?.cron || PRESETS[0].cron);
  const [tarea, setTarea] = useState(task?.tarea || '');
  const [busy, setBusy] = useState(false);
  // CWP 5.0: además de cron, cola continua (cada N min) y evento MCP (tool de lectura vigilada)
  const [tipo, setTipo] = useState<'cron' | 'cola' | 'evento'>(task?.tipo || 'cron');
  const [cada, setCada] = useState(String(task?.cada_min || 15));
  const [mcp, setMcp] = useState(task?.evento?.mcp || '');
  const [tool, setTool] = useState(task?.evento?.tool || '');
  const [args, setArgs] = useState(task?.evento?.args ? JSON.stringify(task.evento.args) : '{}');

  useEffect(() => {
    if (!task) apiService.listAgents().then(setAgents).catch(() => setAgents([]));
  }, [task]);

  const save = async () => {
    setBusy(true);
    try {
      if (task) await scheduledApi.update(task, tipo === 'cron' ? { cron, tarea } : { tarea });
      else if (tipo === 'cron') await scheduledApi.create(agente, cron, tarea);
      else if (tipo === 'cola') await scheduledApi.create(agente, null, tarea, { cada_min: Number(cada) || 15 });
      else {
        let parsed: Record<string, unknown>;
        try {
          parsed = JSON.parse(args || '{}');
        } catch {
          throw new Error('Los argumentos de la tool deben ser JSON');
        }
        await scheduledApi.create(agente, null, tarea, { cada_min: Number(cada) || 5, evento: { mcp, tool, args: parsed } });
      }
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  const preset = PRESETS.find((p) => p.cron === cron)?.cron ?? '';

  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>{task ? 'Editar tarea del agente' : 'Nueva tarea del agente'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        {task ? (
          <TextField size="small" label="Agente" value={task.agente_nombre} disabled />
        ) : (
          <TextField select size="small" label="Agente" value={agente} onChange={(e) => setAgente(e.target.value)}>
            {agents.map((a) => (
              <MenuItem key={a.slug} value={a.slug}>
                {a.name}
              </MenuItem>
            ))}
          </TextField>
        )}
        <TextField
          size="small"
          label="Tarea (lo que se le pide al agente)"
          value={tarea}
          onChange={(e) => setTarea(e.target.value)}
          multiline
          minRows={3}
        />
        <TextField
          select
          size="small"
          label="Disparador"
          value={tipo}
          disabled={Boolean(task)}
          onChange={(e) => setTipo(e.target.value as 'cron' | 'cola' | 'evento')}
          helperText="Los agentes trabajan 24/7 en el servidor, haya o no alguien conectado"
        >
          <MenuItem value="cron">Programada (cron)</MenuItem>
          <MenuItem value="cola">Cola continua: revisa su trabajo cada N minutos</MenuItem>
          <MenuItem value="evento">Evento MCP: cuando cambie lo que devuelve una tool de lectura</MenuItem>
        </TextField>
        {tipo !== 'cron' && (
          <TextField size="small" type="number" label="Cada (minutos)" value={cada} disabled={Boolean(task)}
            onChange={(e) => setCada(e.target.value)} inputProps={{ min: 1, max: 1440 }} />
        )}
        {tipo === 'evento' && !task && (
          <>
            <Box sx={{ display: 'flex', gap: 2 }}>
              <TextField size="small" label="Conector MCP (slug)" value={mcp} onChange={(e) => setMcp(e.target.value)} sx={{ flex: 1 }} />
              <TextField size="small" label="Tool de lectura" value={tool} onChange={(e) => setTool(e.target.value)} sx={{ flex: 1 }} />
            </Box>
            <TextField size="small" label="Argumentos (JSON)" value={args} onChange={(e) => setArgs(e.target.value)}
              inputProps={{ style: { fontFamily: 'monospace' } }} />
          </>
        )}
        {tipo === 'cron' && (<>
        <TextField
          select
          size="small"
          label="Frecuencia"
          value={preset}
          onChange={(e) => e.target.value && setCron(e.target.value)}
          SelectProps={{ displayEmpty: true }}
          InputLabelProps={{ shrink: true }}
        >
          <MenuItem value="">
            <em>Personalizada</em>
          </MenuItem>
          {PRESETS.map((p) => (
            <MenuItem key={p.cron} value={p.cron}>
              {p.label}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          size="small"
          label="Expresión cron"
          value={cron}
          onChange={(e) => setCron(e.target.value)}
          helperText="minuto hora día-del-mes mes día-de-la-semana (1 = lunes). Ej.: 30 8 * * 1-5"
          inputProps={{ style: { fontFamily: 'monospace' } }}
        />
        </>)}
        {!task && (
          <Typography variant="caption" color="text.secondary">
            La tarea se crea desactivada: actívala desde la lista cuando quieras que empiece.
          </Typography>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || tarea.trim().length < 3 || (!task && !agente)}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}
