/**
 * CWP 3.0 Spider · Descubrimiento: campañas, etiquetado, procesos reales, hallazgos y reglas.
 */
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  IconButton,
  LinearProgress,
  MenuItem,
  Paper,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import RefreshIcon from '@mui/icons-material/Refresh';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
import { KpiStrip, PageHeader, PageShell } from '../components/ui';
import { CaseTimeline } from '../components/spider/CaseTimeline';
import { useAuth } from '../contexts/AuthContext';
import { apiService } from '../services/api';
import {
  Activity,
  Artifact,
  CAMPAIGN_STATUS,
  CLASS_COLOR,
  CLASS_LABEL,
  Campaign,
  CaseRow,
  CaseTimeline as CaseTimelineData,
  Clase,
  FINDING_LABEL,
  Finding,
  Integration,
  ProcessDetail,
  Quality,
  UnitAgent,
  duration,
  pct,
  spiderApi,
  when,
} from '../services/spiderApi';
import { colors, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';

const CLASSES: Clase[] = ['entregable', 'coordinacion', 'produccion', 'estado', 'ruido'];

function useCanEdit() {
  const { user, access } = useAuth();
  return canEditPage('descubrimiento', user, access);
}

function StatusChip({ value }: { value: string }) {
  const s = CAMPAIGN_STATUS[value] || { label: value, color: 'default' as const };
  return <Chip size="small" color={s.color} label={s.label} />;
}

function ClassChip({ value, auto }: { value: string | null; auto?: boolean }) {
  if (!value) return <Chip size="small" variant="outlined" label="sin clase" />;
  return (
    <Chip size="small" color={CLASS_COLOR[value] || 'default'} variant={auto ? 'outlined' : 'filled'}
      label={CLASS_LABEL[value] || value} />
  );
}

export function DescubrimientoPage() {
  const { campaignId } = useParams<{ campaignId: string }>();
  return campaignId ? <CampaignDetail id={campaignId} /> : <CampaignList />;
}

// ═════════════════════════════ lista ═════════════════════════════

function CampaignList() {
  const navigate = useNavigate();
  const canEdit = useCanEdit();
  const [data, setData] = useState<Awaited<ReturnType<typeof spiderApi.summary>> | null>(null);
  const [unit, setUnit] = useState<UnitAgent[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [creating, setCreating] = useState(false);
  const [integrations, setIntegrations] = useState(false);

  const reload = useCallback(() => {
    spiderApi.summary().then(setData).catch((e) => setError(errorMessage(e)));
    spiderApi.unit().then(setUnit).catch(() => setUnit([]));
  }, []);
  useEffect(reload, [reload]);

  const runDemo = async () => {
    setBusy(true);
    setError('');
    try {
      const r = await spiderApi.demo();
      navigate(`/app/descubrimiento/${r.campana_id}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const install = async () => {
    try {
      await spiderApi.installUnit();
      reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <PageShell>
      <PageHeader
        eyebrow="Transformación · Kiril Spider"
        title="Descubrimiento de procesos reales"
        subtitle="La araña lee correo, SharePoint, Jira y carpetas (solo metadatos y seudónimos), reconstruye cómo se trabaja de verdad y lo compara con el proceso oficial."
        actions={
          canEdit ? (
            <Stack direction="row" spacing={1}>
              <Button variant="outlined" onClick={() => setIntegrations(true)}>Integraciones</Button>
              <Button variant="outlined" onClick={runDemo} disabled={busy}>
                {busy ? <CircularProgress size={18} sx={{ mr: 1 }} /> : null}Campaña de demostración
              </Button>
              <Button variant="contained" onClick={() => setCreating(true)}>Nueva campaña</Button>
            </Stack>
          ) : undefined
        }
      />
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
      {busy && <Alert severity="info" sx={{ mb: 2 }}>Generando la empresa de demostración, sincronizando y analizando…</Alert>}
      {data && (
        <KpiStrip
          layout="grid"
          items={[
            { value: data.campanas.length, label: 'Campañas' },
            { value: data.hallazgos_abiertos, label: 'Hallazgos abiertos' },
            { value: data.oportunidades, label: 'Oportunidades' },
            { value: data.propuestas_pendientes, label: 'Propuestas pendientes' },
          ]}
        />
      )}
      <Typography variant="h6" sx={{ mt: 4, mb: 1.5 }}>Campañas</Typography>
      {!data ? (
        <LinearProgress />
      ) : data.campanas.length === 0 ? (
        <Alert severity="info">
          Aún no hay campañas. Crea una con su base legal (EIPD) y sus fuentes, o lanza la campaña de demostración con datos ficticios.
        </Alert>
      ) : (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Campaña</TableCell>
                <TableCell>Estado</TableCell>
                <TableCell>Fuentes</TableCell>
                <TableCell align="right">Eventos</TableCell>
                <TableCell align="right">Casos</TableCell>
                <TableCell>Calidad</TableCell>
                <TableCell>Último análisis</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {data.campanas.map((c) => (
                <TableRow key={c.id} hover sx={{ cursor: 'pointer' }} onClick={() => navigate(`/app/descubrimiento/${c.id}`)}>
                  <TableCell>
                    <Typography variant="body2">{c.nombre}</Typography>
                    <Typography variant="caption" color="text.secondary">Contenido: {c.nivel_contenido}</Typography>
                  </TableCell>
                  <TableCell>
                    <StatusChip value={c.estado} /> {c.en_ejecucion && <CircularProgress size={12} sx={{ ml: 1 }} />}
                  </TableCell>
                  <TableCell>{c.fuentes.map((f) => f.tipo_nombre).join(', ') || '—'}</TableCell>
                  <TableCell align="right">{c.contadores.eventos ?? '—'}</TableCell>
                  <TableCell align="right">{c.contadores.casos ?? '—'}</TableCell>
                  <TableCell>
                    {c.calidad ? (
                      <Chip size="small" color={c.calidad.supera_puerta ? 'success' : 'warning'}
                        label={c.calidad.supera_puerta ? 'supera la puerta' : 'por debajo'} />
                    ) : '—'}
                  </TableCell>
                  <TableCell>{when(c.analizada)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}

      <Typography variant="h6" sx={{ mt: 4, mb: 1.5 }}>Unidad de Transformación</Typography>
      <Grid container spacing={2}>
        {unit.map((u) => (
          <Grid item xs={12} md={6} lg={3} key={u.rol}>
            <Paper variant="outlined" sx={{ p: 2, height: '100%' }}>
              <Typography variant="subtitle2">{u.nombre}</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{u.mision}</Typography>
              <Box sx={{ mt: 1.5 }}>
                {u.agente ? (
                  <Chip size="small" color={u.agente.activo ? 'success' : 'default'}
                    label={u.agente.activo ? 'instalado y activo' : 'instalado (inactivo)'} />
                ) : (
                  <Chip size="small" variant="outlined" label="no instalado" />
                )}
              </Box>
            </Paper>
          </Grid>
        ))}
      </Grid>
      {canEdit && unit.some((u) => !u.agente) && (
        <Button sx={{ mt: 2 }} variant="outlined" onClick={install}>Instalar los digital workers de Transformación</Button>
      )}

      {creating && <NewCampaignDialog onClose={() => setCreating(false)} onCreated={(id) => navigate(`/app/descubrimiento/${id}`)} />}
      {integrations && <IntegrationsDialog onClose={() => setIntegrations(false)} />}
    </PageShell>
  );
}

function lines(text: string): string[] {
  return text.split('\n').map((l) => l.trim()).filter(Boolean);
}

function NewCampaignDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (id: string) => void }) {
  const [f, setF] = useState({
    name: '',
    description: '',
    content_level: 'metadatos',
    claves: 'factura=F-\\d{4}-\\d{4}',
    dominios: '',
    buzones_excluidos: '',
    rutas_excluidas: '',
    retencion: '180',
    presupuesto: '300000',
    eipd_ref: '',
    aprobado_por: '',
    informacion_plantilla: false,
    consulta_rlt: false,
  });
  const [error, setError] = useState('');
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  const save = async () => {
    try {
      const claves = lines(f.claves).map((l) => {
        const [nombre, ...rest] = l.split('=');
        return { nombre: nombre.trim(), patron: rest.join('=').trim() };
      });
      const r = await spiderApi.createCampaign({
        name: f.name,
        description: f.description,
        content_level: f.content_level,
        scope: {
          claves_correlacion: claves,
          dominios_internos: lines(f.dominios),
          exclusiones: { buzones: lines(f.buzones_excluidos), rutas: lines(f.rutas_excluidas) },
          retencion_dias: Number(f.retencion) || 0,
          presupuesto_tokens: Number(f.presupuesto) || 0,
        },
        legal: {
          eipd_ref: f.eipd_ref,
          aprobado_por: f.aprobado_por,
          informacion_plantilla: f.informacion_plantilla,
          consulta_rlt: f.consulta_rlt,
        },
      });
      onCreated(r.id);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>Nueva campaña de descubrimiento</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2} sx={{ mt: 0 }}>
          <Grid item xs={12} md={8}><TextField label="Nombre" fullWidth value={f.name} onChange={set('name')} /></Grid>
          <Grid item xs={12} md={4}>
            <TextField select label="Nivel de contenido" fullWidth value={f.content_level} onChange={set('content_level')}
              helperText="Por defecto solo metadatos">
              <MenuItem value="metadatos">Metadatos</MenuItem>
              <MenuItem value="muestra">Muestra (extractos)</MenuItem>
              <MenuItem value="contenido">Contenido</MenuItem>
            </TextField>
          </Grid>
          <Grid item xs={12}><TextField label="Descripción" fullWidth value={f.description} onChange={set('description')} /></Grid>
          <Grid item xs={12} md={6}>
            <TextField label="Claves de correlación (nombre=expresión, una por línea)" fullWidth multiline minRows={3}
              value={f.claves} onChange={set('claves')} helperText="Las claves de Jira se detectan siempre" />
          </Grid>
          <Grid item xs={12} md={6}>
            <TextField label="Dominios internos (uno por línea)" fullWidth multiline minRows={3} value={f.dominios}
              onChange={set('dominios')} helperText="Vacío: se deducen de los correos del organigrama" />
          </Grid>
          <Grid item xs={12} md={6}>
            <TextField label="Buzones excluidos" fullWidth multiline minRows={2} value={f.buzones_excluidos} onChange={set('buzones_excluidos')} />
          </Grid>
          <Grid item xs={12} md={6}>
            <TextField label="Rutas excluidas (prefijos)" fullWidth multiline minRows={2} value={f.rutas_excluidas} onChange={set('rutas_excluidas')} />
          </Grid>
          <Grid item xs={6} md={3}><TextField label="Retención (días)" fullWidth value={f.retencion} onChange={set('retencion')} /></Grid>
          <Grid item xs={6} md={3}><TextField label="Presupuesto de tokens" fullWidth value={f.presupuesto} onChange={set('presupuesto')} /></Grid>
          <Grid item xs={12}><Typography variant="subtitle2" sx={{ mt: 1 }}>Base legal (obligatoria para arrancar)</Typography></Grid>
          <Grid item xs={12} md={6}><TextField label="Referencia de la EIPD" fullWidth value={f.eipd_ref} onChange={set('eipd_ref')} /></Grid>
          <Grid item xs={12} md={6}><TextField label="Aprobada por (DPO / dirección)" fullWidth value={f.aprobado_por} onChange={set('aprobado_por')} /></Grid>
          <Grid item xs={12} md={6}>
            <FormControlLabel control={<Checkbox checked={f.informacion_plantilla} onChange={set('informacion_plantilla')} />}
              label="Se ha informado a la plantilla" />
          </Grid>
          <Grid item xs={12} md={6}>
            <FormControlLabel control={<Checkbox checked={f.consulta_rlt} onChange={set('consulta_rlt')} />}
              label="Consulta a la representación legal de los trabajadores" />
          </Grid>
        </Grid>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button variant="contained" onClick={save} disabled={f.name.trim().length < 3}>Crear campaña</Button>
      </DialogActions>
    </Dialog>
  );
}

function IntegrationsDialog({ onClose }: { onClose: () => void }) {
  const [list, setList] = useState<Integration[]>([]);
  const [m365, setM365] = useState({ tenant_id: '', client_id: '', client_secret: '', buzones_permitidos: '' });
  const [jira, setJira] = useState({ base_url: '', email: '', api_token: '', pat: '' });
  const [msg, setMsg] = useState<{ sev: 'success' | 'error'; text: string } | null>(null);
  const reload = () => spiderApi.integrations().then(setList).catch(() => setList([]));
  useEffect(() => {
    reload();
  }, []);
  const save = async (provider: string, data: Record<string, string>) => {
    try {
      const clean: Record<string, unknown> = {};
      Object.entries(data).forEach(([k, v]) => {
        if (v) clean[k] = k === 'buzones_permitidos' ? lines(v.replace(/,/g, '\n')) : v;
      });
      await spiderApi.saveIntegration(provider, clean as Record<string, string>);
      setMsg({ sev: 'success', text: 'Guardado (cifrado). El secreto no se vuelve a mostrar.' });
      reload();
    } catch (e) {
      setMsg({ sev: 'error', text: errorMessage(e) });
    }
  };
  const state = (p: string) => list.find((i) => i.proveedor === p);
  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>Integraciones de la araña</DialogTitle>
      <DialogContent>
        {msg && <Alert severity={msg.sev} sx={{ mb: 2 }}>{msg.text}</Alert>}
        <Typography variant="subtitle2">Microsoft 365 (Graph, permisos de aplicación)</Typography>
        <Typography variant="caption" color="text.secondary">
          {state('m365')?.conectado ? `Conectado · ${state('m365')?.cuenta} · ${state('m365')?.secreto}` : 'Sin conectar'} ·
          Permisos: Mail.ReadBasic.All (metadatos), Sites.Selected; Mail.Read solo para nivel muestra/contenido con Application Access Policy.
        </Typography>
        <Grid container spacing={2} sx={{ mt: 0.5, mb: 3 }}>
          <Grid item xs={12} md={4}><TextField label="Tenant ID" fullWidth size="small" value={m365.tenant_id} onChange={(e) => setM365({ ...m365, tenant_id: e.target.value })} /></Grid>
          <Grid item xs={12} md={4}><TextField label="Client ID" fullWidth size="small" value={m365.client_id} onChange={(e) => setM365({ ...m365, client_id: e.target.value })} /></Grid>
          <Grid item xs={12} md={4}><TextField label="Client secret" type="password" fullWidth size="small" value={m365.client_secret} onChange={(e) => setM365({ ...m365, client_secret: e.target.value })} /></Grid>
          <Grid item xs={12}><TextField label="Buzones que pueden usar los agentes (separados por comas)" fullWidth size="small" value={m365.buzones_permitidos} onChange={(e) => setM365({ ...m365, buzones_permitidos: e.target.value })} /></Grid>
          <Grid item xs={12}>
            <Button variant="outlined" onClick={() => save('m365', m365)}>Guardar Microsoft 365</Button>
            {state('m365')?.conectado && <Button color="error" sx={{ ml: 1 }} onClick={() => spiderApi.deleteIntegration('m365').then(reload)}>Desconectar</Button>}
          </Grid>
        </Grid>
        <Typography variant="subtitle2">Jira</Typography>
        <Typography variant="caption" color="text.secondary">
          {state('jira')?.conectado ? `Conectado · ${state('jira')?.cuenta} · ${state('jira')?.secreto}` : 'Sin conectar'} · Cloud: email + API token · Data Center: token personal (PAT)
        </Typography>
        <Grid container spacing={2} sx={{ mt: 0.5 }}>
          <Grid item xs={12} md={6}><TextField label="URL base" fullWidth size="small" value={jira.base_url} onChange={(e) => setJira({ ...jira, base_url: e.target.value })} /></Grid>
          <Grid item xs={12} md={6}><TextField label="Email (Cloud)" fullWidth size="small" value={jira.email} onChange={(e) => setJira({ ...jira, email: e.target.value })} /></Grid>
          <Grid item xs={12} md={6}><TextField label="API token (Cloud)" type="password" fullWidth size="small" value={jira.api_token} onChange={(e) => setJira({ ...jira, api_token: e.target.value })} /></Grid>
          <Grid item xs={12} md={6}><TextField label="PAT (Data Center)" type="password" fullWidth size="small" value={jira.pat} onChange={(e) => setJira({ ...jira, pat: e.target.value })} /></Grid>
          <Grid item xs={12}>
            <Button variant="outlined" onClick={() => save('jira', jira)}>Guardar Jira</Button>
            {state('jira')?.conectado && <Button color="error" sx={{ ml: 1 }} onClick={() => spiderApi.deleteIntegration('jira').then(reload)}>Desconectar</Button>}
          </Grid>
        </Grid>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cerrar</Button></DialogActions>
    </Dialog>
  );
}

// ═════════════════════════════ detalle ═════════════════════════════

type DetailTab = 'resumen' | 'etiquetado' | 'procesos' | 'hallazgos' | 'artefactos' | 'reglas';

function CampaignDetail({ id }: { id: string }) {
  const navigate = useNavigate();
  const canEdit = useCanEdit();
  const [camp, setCamp] = useState<Campaign | null>(null);
  const [tab, setTab] = useState<DetailTab>('resumen');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  const reload = useCallback(() => {
    spiderApi.campaign(id).then(setCamp).catch((e) => setError(errorMessage(e)));
  }, [id]);
  useEffect(() => {
    reload();
  }, [reload]);
  useEffect(() => {
    if (!camp?.en_ejecucion) return;
    const t = window.setInterval(reload, 5000);
    return () => window.clearInterval(t);
  }, [camp?.en_ejecucion, reload]);

  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    setError('');
    try {
      await fn();
      if (ok) setInfo(ok);
      reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  if (!camp) return <PageShell><LinearProgress /></PageShell>;
  const active = camp.estado === 'en_curso' || camp.estado === 'continua';
  return (
    <PageShell>
      <Button component={RouterLink} to="/app/descubrimiento" startIcon={<ArrowBackIcon />} size="small" sx={{ mb: 1 }}>
        Campañas
      </Button>
      <PageHeader
        eyebrow="Campaña de descubrimiento"
        title={camp.nombre}
        subtitle={camp.descripcion || undefined}
        actions={
          canEdit ? (
            <Stack direction="row" spacing={1} alignItems="center">
              <StatusChip value={camp.estado} />
              {camp.en_ejecucion && <Chip size="small" icon={<CircularProgress size={12} />} label="analizando" />}
              {(camp.estado === 'borrador' || camp.estado === 'pausada') && (
                <Button variant="contained" onClick={() => act(() => spiderApi.start(id), 'Campaña arrancada: la araña empieza a leer')}>
                  Arrancar
                </Button>
              )}
              {active && <Button variant="outlined" onClick={() => act(() => spiderApi.run(id), 'Sincronización y análisis en marcha')}>Ejecutar ahora</Button>}
              {!active && camp.contadores.eventos ? (
                <Button variant="outlined" onClick={() => act(() => spiderApi.run(id, false), 'Reanálisis en marcha')}>Reanalizar</Button>
              ) : null}
              {active && <Button onClick={() => act(() => spiderApi.pause(id))}>Pausar</Button>}
              {camp.estado !== 'cerrada' && <Button onClick={() => act(() => spiderApi.close(id))}>Cerrar</Button>}
              <IconButton aria-label="Eliminar campaña" onClick={() => {
                if (window.confirm('¿Eliminar la campaña y todos sus datos (eventos, casos, hallazgos)?')) {
                  spiderApi.deleteCampaign(id).then(() => navigate('/app/descubrimiento')).catch((e) => setError(errorMessage(e)));
                }
              }}>
                <DeleteOutlineIcon />
              </IconButton>
            </Stack>
          ) : <StatusChip value={camp.estado} />
        }
      />
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2, whiteSpace: 'pre-line' }}>{error}</Alert>}
      {info && <Alert severity="success" onClose={() => setInfo('')} sx={{ mb: 2 }}>{info}</Alert>}
      {camp.pendiente_legal.length > 0 && camp.estado === 'borrador' && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          Para arrancar falta: {camp.pendiente_legal.join(' · ')}
        </Alert>
      )}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }} variant="scrollable">
        <Tab value="resumen" label="Resumen" />
        <Tab value="etiquetado" label="Etiquetado" />
        <Tab value="procesos" label={`Procesos reales${camp.procesos?.length ? ` · ${camp.procesos.length}` : ''}`} />
        <Tab value="hallazgos" label="Hallazgos" />
        <Tab value="artefactos" label="Artefactos" />
        <Tab value="reglas" label="Reglas" />
      </Tabs>
      {tab === 'resumen' && <SummaryTab camp={camp} canEdit={canEdit} onChange={reload} onError={setError} />}
      {tab === 'etiquetado' && <LabelingTab id={id} canEdit={canEdit} />}
      {tab === 'procesos' && <ProcessesTab camp={camp} canEdit={canEdit} />}
      {tab === 'hallazgos' && <FindingsTab id={id} canEdit={canEdit} />}
      {tab === 'artefactos' && <ArtifactsTab id={id} />}
      {tab === 'reglas' && <RulesTab id={id} canEdit={canEdit} />}
    </PageShell>
  );
}

const SOURCE_TEMPLATES: Record<string, Record<string, unknown>> = {
  m365_mail: { buzones: ['facturas@empresa.es'], carpetas: ['inbox', 'sentitems'] },
  sharepoint: { sitios: ['https://empresa.sharepoint.com/sites/administracion'], max_versiones: 50 },
  onedrive: { usuarios: ['persona@empresa.es'] },
  jira: { proyectos: ['FIN'], jql_extra: '' },
  fs: { ruta: 'contabilidad', patrones: ['*.xlsx', '*.csv', '*.pdf'], usuarios: {} },
  gmail: { consulta: 'newer_than:180d' },
  demo: { casos: 160, dias: 120, mejora_desde_dias: 20, seed: 7 },
};

function SummaryTab({ camp, canEdit, onChange, onError }: { camp: Campaign; canEdit: boolean; onChange: () => void; onError: (m: string) => void }) {
  const [kind, setKind] = useState('m365_mail');
  const [name, setName] = useState('');
  const [config, setConfig] = useState(JSON.stringify(SOURCE_TEMPLATES.m365_mail, null, 2));
  const [tests, setTests] = useState<Record<string, string>>({});
  const c = camp.contadores;
  const add = async () => {
    try {
      await spiderApi.addSource(camp.id, { kind, name: name || kind, config: JSON.parse(config) });
      setName('');
      onChange();
    } catch (e) {
      onError(e instanceof SyntaxError ? 'La configuración no es JSON válido' : errorMessage(e));
    }
  };
  const total = Object.values(camp.por_clase || {}).reduce((a, b) => a + b, 0) || 1;
  return (
    <Box>
      <KpiStrip
        layout="grid"
        items={[
          { value: c.artefactos ?? 0, label: 'Artefactos' },
          { value: c.eventos ?? 0, label: 'Eventos' },
          { value: c.actores ?? 0, label: 'Actores (seudónimos)' },
          { value: c.casos ?? 0, label: 'Casos reconstruidos' },
          { value: c.excluidos ?? 0, label: 'Excluidos por privacidad' },
          { value: `${Math.round((camp.tokens / Math.max(1, camp.presupuesto_tokens)) * 100)} %`, label: 'Presupuesto de IA usado' },
        ]}
      />
      <Grid container spacing={2} sx={{ mt: 2 }}>
        <Grid item xs={12} md={6}>
          <Paper variant="outlined" sx={{ p: 2, height: '100%' }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Clasificación de artefactos</Typography>
            {CLASSES.map((k) => (
              <Box key={k} sx={{ mb: 1 }}>
                <Stack direction="row" justifyContent="space-between">
                  <Typography variant="body2">{CLASS_LABEL[k]}</Typography>
                  <Typography variant="body2" sx={{ fontFamily: typography.fontFamilyMono }}>{camp.por_clase?.[k] ?? 0}</Typography>
                </Stack>
                <LinearProgress variant="determinate" value={((camp.por_clase?.[k] ?? 0) / total) * 100} />
              </Box>
            ))}
            {camp.calidad && (
              <Alert severity={camp.calidad.supera_puerta ? 'success' : 'warning'} sx={{ mt: 2 }}>
                {camp.calidad.supera_puerta
                  ? `El clasificador supera la puerta de calidad (${camp.calidad.etiquetas} etiquetas, exactitud ${pct(camp.calidad.exactitud)}).`
                  : `Puerta de calidad no superada: ${camp.calidad.motivo}. Etiqueta en la pestaña «Etiquetado».`}
              </Alert>
            )}
          </Paper>
        </Grid>
        <Grid item xs={12} md={6}>
          <Paper variant="outlined" sx={{ p: 2, height: '100%' }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Base legal y alcance</Typography>
            <Typography variant="body2">EIPD: {String(camp.legal?.eipd_ref || '—')}</Typography>
            <Typography variant="body2">Aprobada por: {String(camp.legal?.aprobado_por || '—')}</Typography>
            <Typography variant="body2">Plantilla informada: {camp.legal?.informacion_plantilla ? 'sí' : 'no'}</Typography>
            <Typography variant="body2">Nivel de contenido: {camp.nivel_contenido}</Typography>
            <Typography variant="body2">Retención: {String((camp.alcance as Record<string, unknown>)?.retencion_dias ?? '—')} días</Typography>
            <Typography variant="body2" sx={{ mt: 1 }} color="text.secondary">
              Arrancada {when(camp.arrancada)} · Sincronizada {when(camp.sincronizada)} · Analizada {when(camp.analizada)}
            </Typography>
          </Paper>
        </Grid>
      </Grid>
      <Typography variant="h6" sx={{ mt: 4, mb: 1 }}>Fuentes</Typography>
      <Paper variant="outlined">
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Fuente</TableCell>
              <TableCell>Tipo</TableCell>
              <TableCell>Estado</TableCell>
              <TableCell align="right">Elementos</TableCell>
              <TableCell>Sincronizada</TableCell>
              <TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {camp.fuentes.map((s) => (
              <TableRow key={s.id}>
                <TableCell>
                  {s.nombre}
                  {s.error && <Typography variant="caption" color="error" display="block">{s.error}</Typography>}
                  {tests[s.id] && <Typography variant="caption" display="block">{tests[s.id]}</Typography>}
                </TableCell>
                <TableCell>{s.tipo_nombre}</TableCell>
                <TableCell><Chip size="small" label={s.estado} color={s.estado === 'error' ? 'error' : s.estado === 'activa' ? 'success' : 'default'} /></TableCell>
                <TableCell align="right">{s.elementos}</TableCell>
                <TableCell>{when(s.sincronizada)}</TableCell>
                <TableCell align="right">
                  {canEdit && (
                    <Stack direction="row" spacing={1} justifyContent="flex-end">
                      <Button size="small" onClick={() => spiderApi.testSource(s.id).then((r) => setTests({ ...tests, [s.id]: r.ok ? 'Conexión correcta' : `Error: ${r.error}` }))}>Probar</Button>
                      <Button size="small" onClick={() => spiderApi.patchSource(s.id, { status: s.estado === 'pausada' ? 'activa' : 'pausada' }).then(onChange)}>
                        {s.estado === 'pausada' ? 'Reanudar' : 'Pausar'}
                      </Button>
                      <Button size="small" color="error" onClick={() => spiderApi.deleteSource(s.id).then(onChange)}>Quitar</Button>
                    </Stack>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Paper>
      {canEdit && camp.estado !== 'cerrada' && (
        <Paper variant="outlined" sx={{ p: 2, mt: 2 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>Añadir fuente</Typography>
          <Grid container spacing={2}>
            <Grid item xs={12} md={3}>
              <TextField select label="Tipo" size="small" fullWidth value={kind} onChange={(e) => { setKind(e.target.value); setConfig(JSON.stringify(SOURCE_TEMPLATES[e.target.value] || {}, null, 2)); }}>
                <MenuItem value="m365_mail">Correo de Microsoft 365</MenuItem>
                <MenuItem value="sharepoint">SharePoint</MenuItem>
                <MenuItem value="onedrive">OneDrive</MenuItem>
                <MenuItem value="jira">Jira</MenuItem>
                <MenuItem value="fs">Carpetas de red</MenuItem>
                <MenuItem value="gmail">Gmail</MenuItem>
                <MenuItem value="demo">Demostración (ficticia)</MenuItem>
              </TextField>
            </Grid>
            <Grid item xs={12} md={3}><TextField label="Nombre" size="small" fullWidth value={name} onChange={(e) => setName(e.target.value)} /></Grid>
            <Grid item xs={12} md={6}>
              <TextField label="Configuración (JSON, sin secretos)" size="small" fullWidth multiline minRows={3} value={config}
                onChange={(e) => setConfig(e.target.value)} InputProps={{ sx: { fontFamily: typography.fontFamilyMono, fontSize: 12 } }} />
            </Grid>
          </Grid>
          <Button sx={{ mt: 1.5 }} variant="outlined" onClick={add}>Añadir</Button>
        </Paper>
      )}
    </Box>
  );
}

function QualityTable({ q }: { q: Quality }) {
  return (
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>Clase</TableCell>
          <TableCell align="right">Etiquetas</TableCell>
          <TableCell align="right">Predichas</TableCell>
          <TableCell align="right">Precisión</TableCell>
          <TableCell align="right">Cobertura</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {CLASSES.map((c) => (
          <TableRow key={c}>
            <TableCell>{CLASS_LABEL[c]}</TableCell>
            <TableCell align="right">{q.por_clase[c]?.etiquetas ?? 0}</TableCell>
            <TableCell align="right">{q.por_clase[c]?.predichas ?? 0}</TableCell>
            <TableCell align="right">{pct(q.por_clase[c]?.precision)}</TableCell>
            <TableCell align="right">{pct(q.por_clase[c]?.cobertura)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function LabelingTab({ id, canEdit }: { id: string; canEdit: boolean }) {
  const [data, setData] = useState<{ cola: Artifact[]; calidad: Quality } | null>(null);
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');
  const reload = useCallback(() => spiderApi.labeling(id).then(setData).catch((e) => setError(errorMessage(e))), [id]);
  useEffect(() => {
    reload();
  }, [reload]);
  const label = async (a: Artifact, c: Clase) => {
    try {
      await spiderApi.label(id, a.id, c);
      setData((d) => (d ? { ...d, cola: d.cola.filter((x) => x.id !== a.id) } : d));
    } catch (e) {
      setError(errorMessage(e));
    }
  };
  if (!data) return <LinearProgress />;
  const q = data.calidad;
  return (
    <Grid container spacing={2}>
      <Grid item xs={12} md={5}>
        <Paper variant="outlined" sx={{ p: 2 }}>
          <Typography variant="subtitle2">Calidad del clasificador</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            {q.etiquetas} etiquetas (mínimo {q.minimo}) · umbral de precisión {pct(q.umbral)} en entregable y coordinación
          </Typography>
          <QualityTable q={q} />
          <Alert severity={q.supera_puerta ? 'success' : 'warning'} sx={{ mt: 2 }}>
            {q.supera_puerta ? 'Supera la puerta: los hallazgos se calculan con este clasificador.' : q.motivo}
          </Alert>
          {canEdit && (
            <Button sx={{ mt: 2 }} variant="outlined" onClick={() => spiderApi.retrain(id).then((r) => { setMsg(r.entrenado ? 'Modelo reentrenado y reclasificado' : `Aún no: ${r.etiquetas}/${r.minimo} etiquetas`); reload(); }).catch((e) => setError(errorMessage(e)))}>
              Reentrenar con las etiquetas
            </Button>
          )}
          {msg && <Alert severity="info" sx={{ mt: 1 }} onClose={() => setMsg('')}>{msg}</Alert>}
        </Paper>
      </Grid>
      <Grid item xs={12} md={7}>
        {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
        <Typography variant="subtitle2" sx={{ mb: 1 }}>Cola de etiquetado (primero lo más dudoso)</Typography>
        {data.cola.length === 0 && <Alert severity="info">No hay artefactos pendientes.</Alert>}
        <Stack spacing={1.5}>
          {data.cola.map((a) => (
            <Paper key={a.id} variant="outlined" sx={{ p: 1.5 }}>
              <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={2}>
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="body2" noWrap title={a.titulo || ''}>{a.titulo || '(sin título)'}</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {a.tipo} · {a.ubicacion || '—'} · {a.versiones} versiones · {a.editores} editores{a.externo ? ' · externo' : ''}
                  </Typography>
                  <Box sx={{ mt: 0.5 }}>
                    <ClassChip value={a.clase_auto} auto />{' '}
                    <Typography variant="caption" color="text.secondary">
                      {a.metodo || '—'} · confianza {pct(a.confianza)} {a.evidencias[0] ? `· ${a.evidencias[0]}` : ''}
                    </Typography>
                  </Box>
                </Box>
              </Stack>
              {canEdit && (
                <Stack direction="row" spacing={0.5} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
                  {CLASSES.map((c) => (
                    <Button key={c} size="small" variant={a.clase_auto === c ? 'contained' : 'outlined'} onClick={() => label(a, c)}>
                      {CLASS_LABEL[c]}
                    </Button>
                  ))}
                </Stack>
              )}
            </Paper>
          ))}
        </Stack>
      </Grid>
    </Grid>
  );
}

function ProcessesTab({ camp, canEdit }: { camp: Campaign; canEdit: boolean }) {
  const procs = camp.procesos || [];
  const [sel, setSel] = useState<string | null>(procs[0]?.clave || null);
  if (!procs.length) {
    return <Alert severity="info">Aún no hay procesos reconstruidos. Ejecuta la campaña (y supera la puerta de calidad).</Alert>;
  }
  return (
    <Grid container spacing={2}>
      <Grid item xs={12} md={3}>
        <Stack spacing={1}>
          {procs.map((p) => (
            <Paper key={p.clave} variant="outlined" onClick={() => setSel(p.clave)}
              sx={{ p: 1.5, cursor: 'pointer', borderColor: sel === p.clave ? colors.text.primary : undefined }}>
              <Typography variant="body2">{p.codigo ? `${p.codigo} · ` : ''}{p.nombre}</Typography>
              <Typography variant="caption" color="text.secondary" display="block">
                {p.casos} casos · {p.casos_mes}/mes · {p.variantes} variantes
              </Typography>
              {p.documentado ? (
                <Chip size="small" label={`ajuste ${p.fitness ?? '—'}`} sx={{ mt: 0.5 }} />
              ) : (
                <Chip size="small" color="warning" label="no documentado" sx={{ mt: 0.5 }} />
              )}
            </Paper>
          ))}
        </Stack>
      </Grid>
      <Grid item xs={12} md={9}>{sel && <ProcessView campaignId={camp.id} clave={sel} canEdit={canEdit} />}</Grid>
    </Grid>
  );
}

function ProcessView({ campaignId, clave, canEdit }: { campaignId: string; clave: string; canEdit: boolean }) {
  const [d, setD] = useState<ProcessDetail | null>(null);
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [variant, setVariant] = useState<string | undefined>();
  const [acts, setActs] = useState<Activity[]>([]);
  const [timeline, setTimeline] = useState<CaseTimelineData | null>(null);
  const [msg, setMsg] = useState<{ sev: 'success' | 'error'; text: string } | null>(null);
  const [sub, setSub] = useState<'pasos' | 'variantes' | 'casos' | 'actividades' | 'esperas'>('pasos');

  useEffect(() => {
    setD(null);
    spiderApi.process(campaignId, clave).then(setD).catch((e) => setMsg({ sev: 'error', text: errorMessage(e) }));
    spiderApi.activities(campaignId, clave).then(setActs).catch(() => setActs([]));
  }, [campaignId, clave]);
  useEffect(() => {
    spiderApi.processCases(campaignId, clave, variant).then(setCases).catch(() => setCases([]));
  }, [campaignId, clave, variant]);

  const steps = d?.oficial?.pasos.filter((p) => !['inicio', 'fin'].includes(p.tipo)) || [];
  const exportXes = async () => {
    const r = await apiService.http.get(`/descubrimiento/campanas/${campaignId}/xes`, { responseType: 'blob', params: { proceso: d?.oficial ? clave : undefined } });
    const url = URL.createObjectURL(r.data as Blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `spider-${clave.slice(0, 12)}.xes`;
    a.click();
    URL.revokeObjectURL(url);
  };
  if (!d) return <LinearProgress />;
  const a = d.analisis;
  return (
    <Box>
      {msg && <Alert severity={msg.sev} onClose={() => setMsg(null)} sx={{ mb: 2 }}>{msg.text}</Alert>}
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
        <Typography variant="h6">{a.proceso || `${a.grupo} (no documentado)`}</Typography>
        <Stack direction="row" spacing={1}>
          {canEdit && (
            <Button size="small" variant="outlined" onClick={() => spiderApi.document(campaignId, clave).then((r) => setMsg({ sev: 'success', text: `Documentado en el conocimiento: ${r.ruta}` })).catch((e) => setMsg({ sev: 'error', text: errorMessage(e) }))}>
              Documentar proceso real
            </Button>
          )}
          {canEdit && !d.oficial && (
            <Button size="small" variant="outlined" onClick={() => spiderApi.discoverProcess(campaignId, clave).then((r) => setMsg({ sev: 'success', text: `Proceso ${r.codigo} creado como «descubierto» en Organización → Procesos` })).catch((e) => setMsg({ sev: 'error', text: errorMessage(e) }))}>
              Crear proceso en el mapa
            </Button>
          )}
          <Button size="small" onClick={exportXes}>Exportar XES</Button>
        </Stack>
      </Stack>
      <KpiStrip
        layout="grid"
        items={[
          { value: a.casos, label: 'Casos', extras: [`${a.casos_mes} al mes`] },
          { value: duration(a.lead_time_p50_s), label: 'Duración mediana', extras: [`p90 ${duration(a.lead_time_p90_s)}`] },
          { value: a.variantes, label: 'Variantes', extras: [`principal ${pct(a.variante_principal_pct)}`] },
          ...(a.fitness_media !== undefined ? [{ value: a.fitness_media ?? '—', label: 'Ajuste al oficial' }] : []),
          ...(a.registro_oficial_p50_s !== undefined ? [{ value: duration(a.registro_oficial_p50_s), label: 'Hasta el sistema oficial', tone: (a.registro_oficial_p50_s || 0) > 86400 ? 'warning' as const : undefined }] : []),
          { value: a.traspasos_medios, label: 'Traspasos por caso' },
        ]}
      />
      <Tabs value={sub} onChange={(_, v) => setSub(v)} sx={{ mt: 2, mb: 1 }}>
        {d.oficial && <Tab value="pasos" label="Oficial frente a real" />}
        <Tab value="variantes" label="Variantes" />
        <Tab value="esperas" label="Esperas" />
        <Tab value="casos" label="Casos" />
        <Tab value="actividades" label="Actividades" />
      </Tabs>
      {sub === 'pasos' && d.oficial && (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Paso oficial</TableCell>
                <TableCell align="right">Observado</TableCell>
                <TableCell align="right">Fuera del sistema</TableCell>
                <TableCell align="right">Omitido</TableCell>
                <TableCell align="right">Retrabajo</TableCell>
                <TableCell align="right">Espera mediana</TableCell>
                <TableCell>DARA · autonomía</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {steps.map((s) => {
                const m = a.pasos?.find((x) => x.key === s.key);
                return (
                  <TableRow key={s.key}>
                    <TableCell>{s.nombre}<Typography variant="caption" color="text.secondary" display="block">{s.tipo}</Typography></TableCell>
                    <TableCell align="right">{pct(m?.observado_pct)}</TableCell>
                    <TableCell align="right" sx={{ color: (m?.fuera_de_sistema_pct || 0) >= 0.3 ? colors.warning.main : undefined }}>{pct(m?.fuera_de_sistema_pct)}</TableCell>
                    <TableCell align="right" sx={{ color: (m?.omitido_pct || 0) >= 0.15 ? colors.warning.main : undefined }}>{pct(m?.omitido_pct)}</TableCell>
                    <TableCell align="right">{pct(m?.retrabajo_pct)}</TableCell>
                    <TableCell align="right">{duration(m?.espera_p50_s)}</TableCell>
                    <TableCell>{s.dara || '—'} · {s.nivel_actual}→{s.nivel_objetivo}</TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
          {a.actividades_sin_paso && a.actividades_sin_paso.length > 0 && (
            <Typography variant="body2" color="text.secondary" sx={{ p: 2 }}>
              Actividades reales sin paso oficial: {a.actividades_sin_paso.join(' · ')}
            </Typography>
          )}
        </Paper>
      )}
      {sub === 'variantes' && (
        <Stack spacing={1}>
          {d.variantes.map((v, i) => (
            <Paper key={v.id} variant="outlined" sx={{ p: 1.5, cursor: 'pointer' }} onClick={() => { setVariant(v.id); setSub('casos'); }}>
              <Typography variant="body2">
                #{i + 1} · {v.casos} casos ({pct(v.casos / Math.max(1, a.casos))}) · mediana {duration(v.lead_time_p50_s)}
              </Typography>
              <Typography variant="caption" color="text.secondary">{v.actividades.join(' → ')}</Typography>
            </Paper>
          ))}
        </Stack>
      )}
      {sub === 'esperas' && (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>De</TableCell><TableCell>A</TableCell><TableCell align="right">Veces</TableCell>
                <TableCell align="right">Espera mediana</TableCell><TableCell align="right">p90</TableCell><TableCell>Calendario</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {[...a.transiciones].sort((x, y) => y.espera_p50_s - x.espera_p50_s).slice(0, 25).map((t) => (
                <TableRow key={`${t.de}>${t.a}`}>
                  <TableCell>{t.de}</TableCell><TableCell>{t.a}</TableCell><TableCell align="right">{t.n}</TableCell>
                  <TableCell align="right">{duration(t.espera_p50_s)}</TableCell><TableCell align="right">{duration(t.espera_p90_s)}</TableCell>
                  <TableCell>{t.calendario || '—'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
      {sub === 'casos' && (
        <Box>
          {variant && <Chip label="Filtrado por variante" onDelete={() => setVariant(undefined)} sx={{ mb: 1 }} />}
          <Paper variant="outlined">
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Caso</TableCell><TableCell>Inicio</TableCell><TableCell align="right">Duración</TableCell>
                  <TableCell align="right">Eventos</TableCell><TableCell>Conformidad</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {cases.map((c) => (
                  <TableRow key={c.id} hover sx={{ cursor: 'pointer' }} onClick={() => spiderApi.caseTimeline(c.id).then(setTimeline)}>
                    <TableCell sx={{ fontFamily: typography.fontFamilyMono }}>{c.clave}</TableCell>
                    <TableCell>{when(c.inicio)}</TableCell>
                    <TableCell align="right">{duration(c.duracion_s)}</TableCell>
                    <TableCell align="right">{c.eventos}</TableCell>
                    <TableCell>
                      {c.fitness !== null ? `ajuste ${c.fitness}` : '—'}
                      {c.fuera_de_sistema?.length ? ` · fuera: ${c.fuera_de_sistema.join(', ')}` : ''}
                      {c.omitidos?.length ? ` · omitidos: ${c.omitidos.join(', ')}` : ''}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
        </Box>
      )}
      {sub === 'actividades' && <ActivitiesTable acts={acts} steps={steps} canEdit={canEdit} onSaved={() => spiderApi.activities(campaignId, clave).then(setActs)} />}
      <Dialog open={!!timeline} onClose={() => setTimeline(null)} maxWidth="lg" fullWidth>
        <DialogTitle>
          Caso {timeline?.clave} {timeline?.proceso ? `· ${timeline.proceso.nombre}` : timeline?.grupo ? `· ${timeline.grupo}` : ''}
        </DialogTitle>
        <DialogContent>{timeline && <CaseTimeline data={timeline} />}</DialogContent>
        <DialogActions><Button onClick={() => setTimeline(null)}>Cerrar</Button></DialogActions>
      </Dialog>
    </Box>
  );
}

function ActivitiesTable({ acts, steps, canEdit, onSaved }: {
  acts: Activity[];
  steps: { key: string; nombre: string }[];
  canEdit: boolean;
  onSaved: () => void;
}) {
  const [edit, setEdit] = useState<Record<string, { nombre: string; paso: string }>>({});
  const save = async (a: Activity) => {
    const e = edit[a.id];
    if (!e) return;
    await spiderApi.patchActivity(a.id, { nombre: e.nombre, paso: e.paso });
    setEdit((x) => {
      const n = { ...x };
      delete n[a.id];
      return n;
    });
    onSaved();
  };
  return (
    <Paper variant="outlined">
      <Alert severity="info" sx={{ m: 1 }}>Los cambios de nombre o de paso se aplican en el próximo análisis y no los pisa el motor.</Alert>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Actividad</TableCell><TableCell>Sistema</TableCell><TableCell>Paso oficial</TableCell>
            <TableCell align="right">Eventos</TableCell><TableCell>Nombrada por</TableCell><TableCell />
          </TableRow>
        </TableHead>
        <TableBody>
          {acts.map((a) => {
            const e = edit[a.id];
            return (
              <TableRow key={a.id}>
                <TableCell>
                  {e ? <TextField size="small" fullWidth value={e.nombre} onChange={(ev) => setEdit({ ...edit, [a.id]: { ...e, nombre: ev.target.value } })} /> : a.nombre}
                </TableCell>
                <TableCell>{a.sistema}{a.oficial ? '' : ' · fuera'}</TableCell>
                <TableCell>
                  {e ? (
                    <TextField select size="small" value={e.paso} onChange={(ev) => setEdit({ ...edit, [a.id]: { ...e, paso: ev.target.value } })} sx={{ minWidth: 160 }}>
                      <MenuItem value="">(ninguno)</MenuItem>
                      {steps.map((s) => <MenuItem key={s.key} value={s.key}>{s.nombre}</MenuItem>)}
                    </TextField>
                  ) : a.paso || '—'}
                </TableCell>
                <TableCell align="right">{a.eventos}</TableCell>
                <TableCell>{a.nombrada_por}</TableCell>
                <TableCell align="right">
                  {canEdit && (e ? (
                    <Button size="small" onClick={() => save(a)}>Guardar</Button>
                  ) : (
                    <Button size="small" onClick={() => setEdit({ ...edit, [a.id]: { nombre: a.nombre, paso: a.paso || '' } })}>Editar</Button>
                  ))}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </Paper>
  );
}

function FindingsTab({ id, canEdit }: { id: string; canEdit: boolean }) {
  const [estado, setEstado] = useState<'abierto' | 'descartado' | 'resuelto'>('abierto');
  const [list, setList] = useState<Finding[] | null>(null);
  const [timeline, setTimeline] = useState<CaseTimelineData | null>(null);
  const reload = useCallback(() => spiderApi.findings(id, estado).then(setList).catch(() => setList([])), [id, estado]);
  useEffect(() => {
    reload();
  }, [reload]);
  const sevColor = (s: string) => (s === 'alta' ? 'error' : s === 'media' ? 'warning' : 'default') as 'error' | 'warning' | 'default';
  return (
    <Box>
      <Tabs value={estado} onChange={(_, v) => setEstado(v)} sx={{ mb: 2 }}>
        <Tab value="abierto" label="Abiertos" /><Tab value="descartado" label="Descartados" /><Tab value="resuelto" label="Resueltos" />
      </Tabs>
      {!list ? <LinearProgress /> : list.length === 0 ? <Alert severity="info">Sin hallazgos.</Alert> : (
        <Stack spacing={1.5}>
          {list.map((f) => (
            <Paper key={f.id} variant="outlined" sx={{ p: 2 }}>
              <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.5 }}>
                <Chip size="small" color={sevColor(f.severidad)} label={f.severidad} />
                <Chip size="small" variant="outlined" label={FINDING_LABEL[f.tipo] || f.tipo} />
                {f.metricas?.estructural ? <Chip size="small" variant="outlined" label="estructural" /> : null}
                <Typography variant="caption" color="text.secondary">{f.casos} casos de evidencia · {f.creado_por}</Typography>
              </Stack>
              <Typography variant="subtitle2">{f.titulo}</Typography>
              <Typography variant="body2" color="text.secondary">{f.descripcion}</Typography>
              <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                {f.evidencias[0] && <Button size="small" onClick={() => spiderApi.caseTimeline(f.evidencias[0]).then(setTimeline)}>Ver un caso</Button>}
                {canEdit && f.estado === 'abierto' && <Button size="small" onClick={() => spiderApi.patchFinding(f.id, 'descartado').then(reload)}>Descartar</Button>}
                {canEdit && f.estado !== 'abierto' && <Button size="small" onClick={() => spiderApi.patchFinding(f.id, 'abierto').then(reload)}>Reabrir</Button>}
              </Stack>
            </Paper>
          ))}
        </Stack>
      )}
      <Dialog open={!!timeline} onClose={() => setTimeline(null)} maxWidth="lg" fullWidth>
        <DialogTitle>Caso {timeline?.clave}</DialogTitle>
        <DialogContent>{timeline && <CaseTimeline data={timeline} />}</DialogContent>
        <DialogActions><Button onClick={() => setTimeline(null)}>Cerrar</Button></DialogActions>
      </Dialog>
    </Box>
  );
}

function ArtifactsTab({ id }: { id: string }) {
  const [clase, setClase] = useState('');
  const [q, setQ] = useState('');
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<{ total: number; artefactos: Artifact[] } | null>(null);
  useEffect(() => {
    const t = window.setTimeout(() => spiderApi.artifacts(id, clase, q, offset).then(setData), 250);
    return () => window.clearTimeout(t);
  }, [id, clase, q, offset]);
  return (
    <Box>
      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
        <TextField select size="small" label="Clase" value={clase} onChange={(e) => { setClase(e.target.value); setOffset(0); }} sx={{ minWidth: 180 }}>
          <MenuItem value="">Todas</MenuItem>
          {CLASSES.map((c) => <MenuItem key={c} value={c}>{CLASS_LABEL[c]}</MenuItem>)}
          <MenuItem value="sin_clasificar">Sin clasificar</MenuItem>
        </TextField>
        <TextField size="small" label="Buscar en títulos" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} />
        <Tooltip title="Recargar"><IconButton onClick={() => spiderApi.artifacts(id, clase, q, offset).then(setData)}><RefreshIcon /></IconButton></Tooltip>
      </Stack>
      {!data ? <LinearProgress /> : (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Título (redactado)</TableCell><TableCell>Tipo</TableCell><TableCell>Clase</TableCell>
                <TableCell>Método</TableCell><TableCell align="right">Versiones</TableCell><TableCell>Claves</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {data.artefactos.map((a) => (
                <TableRow key={a.id}>
                  <TableCell sx={{ maxWidth: 380 }}><Typography variant="body2" noWrap title={a.titulo || ''}>{a.titulo || '—'}</Typography></TableCell>
                  <TableCell>{a.tipo}{a.externo ? ' · ext' : ''}</TableCell>
                  <TableCell><ClassChip value={a.clase} /></TableCell>
                  <TableCell>{a.metodo || '—'} {a.confianza !== null ? `· ${pct(a.confianza)}` : ''}</TableCell>
                  <TableCell align="right">{a.versiones}</TableCell>
                  <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: 11 }}>{a.claves.slice(0, 2).join(' ')}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ p: 1 }}>
            <Typography variant="caption" color="text.secondary">{offset + 1}–{Math.min(offset + 50, data.total)} de {data.total}</Typography>
            <Box>
              <Button size="small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>Anterior</Button>
              <Button size="small" disabled={offset + 50 >= data.total} onClick={() => setOffset(offset + 50)}>Siguiente</Button>
            </Box>
          </Stack>
        </Paper>
      )}
    </Box>
  );
}

function RulesTab({ id, canEdit }: { id: string; canEdit: boolean }) {
  const [text, setText] = useState('');
  const [custom, setCustom] = useState(false);
  const [msg, setMsg] = useState<{ sev: 'success' | 'error'; text: string } | null>(null);
  useEffect(() => {
    spiderApi.rules(id).then((r) => { setText(r.yaml); setCustom(r.personalizadas); });
  }, [id]);
  const lineCount = useMemo(() => text.split('\n').length, [text]);
  return (
    <Box>
      <Alert severity="info" sx={{ mb: 2 }}>
        Escalón 1 del clasificador. Las reglas se evalúan en orden y gana la primera que encaja; lo dudoso pasa al modelo
        entrenado con tus etiquetas y, si sigue sin decidirse, al modelo de IA de la plataforma. {custom ? 'Esta campaña usa reglas propias.' : 'Reglas por defecto.'}
      </Alert>
      {msg && <Alert severity={msg.sev} onClose={() => setMsg(null)} sx={{ mb: 2 }}>{msg.text}</Alert>}
      <TextField multiline fullWidth minRows={Math.min(30, lineCount)} value={text} onChange={(e) => setText(e.target.value)}
        InputProps={{ readOnly: !canEdit, sx: { fontFamily: typography.fontFamilyMono, fontSize: 12 } }} />
      {canEdit && (
        <Button sx={{ mt: 2 }} variant="contained" onClick={() => spiderApi.saveRules(id, text).then((r) => setMsg({ sev: 'success', text: `${r.reglas} reglas guardadas. Se aplican en el próximo análisis.` })).catch((e) => setMsg({ sev: 'error', text: errorMessage(e) }))}>
          Guardar reglas
        </Button>
      )}
    </Box>
  );
}
