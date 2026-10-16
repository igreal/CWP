/**
 * CWP 3.0 Spider · Transformación: oportunidades, propuestas con sus puertas humanas e impacto.
 */
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  LinearProgress,
  Paper,
  Stack,
  Step,
  StepLabel,
  Stepper,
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
import { useCallback, useEffect, useState } from 'react';
import { Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
import { PageHeader, PageShell } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import {
  Factor,
  INTERVENTION_LABEL,
  Opportunity,
  PROPOSAL_STATUS,
  Proposal,
  pct,
  spiderApi,
  when,
} from '../services/spiderApi';
import { colors, typography } from '../theme/designTokens';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';

const FACTOR_LABEL: Record<string, string> = {
  frecuencia: 'Frecuencia',
  esfuerzo: 'Esfuerzo',
  regularidad: 'Regularidad',
  datos: 'Datos',
  riesgo: 'Riesgo',
};

const NEXT_LABEL: Record<string, string> = {
  aprobada: 'Aprobar',
  replay: 'Pasar a replay',
  sombra: 'Activar en sombra',
  hitl: 'Subir a HITL',
  hotl: 'Subir a HOTL',
  implantada: 'Marcar como implantada',
  medida: 'Cerrar con medición',
};

function useCanEdit() {
  const { user, access } = useAuth();
  return canEditPage('transformacion', user, access);
}

export function TransformacionPage() {
  const { proposalId } = useParams<{ proposalId: string }>();
  return proposalId ? <ProposalDetail id={proposalId} /> : <Overview />;
}

function Overview() {
  const [tab, setTab] = useState<'oportunidades' | 'propuestas' | 'impacto'>('oportunidades');
  return (
    <PageShell>
      <PageHeader
        eyebrow="Transformación · Kiril Spider"
        title="Oportunidades y propuestas"
        subtitle="De cada hallazgo sale la intervención más barata que lo resuelve: abandonar, rediseñar, automatizar o, si hace falta juicio, delegar en un digital worker. Nada se activa sin que una persona lo apruebe."
      />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="oportunidades" label="Oportunidades" />
        <Tab value="propuestas" label="Propuestas" />
        <Tab value="impacto" label="Impacto" />
      </Tabs>
      {tab === 'oportunidades' && <OpportunitiesTab />}
      {tab === 'propuestas' && <ProposalsTab />}
      {tab === 'impacto' && <ImpactTab />}
    </PageShell>
  );
}

function FactorChips({ factors }: { factors: Opportunity['factores'] }) {
  return (
    <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
      {Object.keys(FACTOR_LABEL).map((k) => {
        const f = factors[k] as Factor | undefined;
        if (!f) return null;
        return (
          <Tooltip key={k} title={f.explicacion}>
            <Chip size="small" variant="outlined" label={`${FACTOR_LABEL[k]} ${f.valor}`} />
          </Tooltip>
        );
      })}
    </Stack>
  );
}

function OpportunitiesTab() {
  const navigate = useNavigate();
  const canEdit = useCanEdit();
  const [estado, setEstado] = useState('detectada');
  const [list, setList] = useState<Opportunity[] | null>(null);
  const [error, setError] = useState('');
  const [discarding, setDiscarding] = useState<Opportunity | null>(null);
  const [reason, setReason] = useState('');
  const reload = useCallback(() => spiderApi.opportunities(undefined, estado || undefined).then(setList).catch((e) => setError(errorMessage(e))), [estado]);
  useEffect(() => {
    reload();
  }, [reload]);
  const propose = async (o: Opportunity) => {
    try {
      const r = await spiderApi.createProposal(o.id);
      navigate(`/app/transformacion/${r.id}`);
    } catch (e) {
      setError(errorMessage(e));
    }
  };
  return (
    <Box>
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
      <Tabs value={estado} onChange={(_, v) => setEstado(v)} sx={{ mb: 2 }}>
        <Tab value="detectada" label="Detectadas" />
        <Tab value="propuesta" label="Con propuesta" />
        <Tab value="desplegada" label="Desplegadas" />
        <Tab value="descartada" label="Descartadas" />
        <Tab value="" label="Todas" />
      </Tabs>
      {!list ? <LinearProgress /> : list.length === 0 ? <Alert severity="info">No hay oportunidades en este estado.</Alert> : (
        <Stack spacing={1.5}>
          {list.map((o) => (
            <Paper key={o.id} variant="outlined" sx={{ p: 2 }}>
              <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} justifyContent="space-between">
                <Box sx={{ minWidth: 0 }}>
                  <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.5 }}>
                    <Chip size="small" color="primary" label={INTERVENTION_LABEL[o.intervencion] || o.intervencion} />
                    <Typography variant="caption" color="text.secondary">{o.patron} · {o.estado}</Typography>
                  </Stack>
                  <Typography variant="subtitle2">{o.titulo}</Typography>
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{o.descripcion}</Typography>
                  <FactorChips factors={o.factores} />
                  {o.motivo_descarte && <Typography variant="caption" color="text.secondary">Descartada: {o.motivo_descarte}</Typography>}
                </Box>
                <Stack alignItems={{ md: 'flex-end' }} spacing={1} sx={{ flexShrink: 0 }}>
                  <Typography sx={{ fontFamily: typography.fontFamilyHighlight, fontSize: 36, lineHeight: 1 }}>{o.puntuacion}</Typography>
                  <Typography variant="caption" color="text.secondary">puntuación</Typography>
                  {canEdit && o.estado === 'detectada' && (
                    <Stack direction="row" spacing={1}>
                      <Button size="small" variant="contained" onClick={() => propose(o)}>Preparar propuesta</Button>
                      <Button size="small" onClick={() => { setDiscarding(o); setReason(''); }}>Descartar</Button>
                    </Stack>
                  )}
                </Stack>
              </Stack>
            </Paper>
          ))}
        </Stack>
      )}
      <Dialog open={!!discarding} onClose={() => setDiscarding(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Descartar oportunidad</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 2 }}>{discarding?.titulo}</Typography>
          <TextField label="Motivo (queda registrado y el motor no la vuelve a proponer)" fullWidth multiline minRows={2}
            value={reason} onChange={(e) => setReason(e.target.value)} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDiscarding(null)}>Cancelar</Button>
          <Button variant="contained" disabled={reason.trim().length < 3}
            onClick={() => discarding && spiderApi.patchOpportunity(discarding.id, 'descartada', reason).then(() => { setDiscarding(null); reload(); }).catch((e) => setError(errorMessage(e)))}>
            Descartar
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function ProposalsTab() {
  const navigate = useNavigate();
  const [list, setList] = useState<Proposal[] | null>(null);
  useEffect(() => {
    spiderApi.proposals().then(setList).catch(() => setList([]));
  }, []);
  if (!list) return <LinearProgress />;
  if (!list.length) return <Alert severity="info">Aún no hay propuestas. Prepáralas desde las oportunidades o deja que el Arquitecto (DW-T3) las proponga.</Alert>;
  return (
    <Paper variant="outlined">
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Código</TableCell><TableCell>Propuesta</TableCell><TableCell>Intervención</TableCell>
            <TableCell>Estado</TableCell><TableCell>Siguiente puerta</TableCell><TableCell>Creada</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {list.map((p) => (
            <TableRow key={p.id} hover sx={{ cursor: 'pointer' }} onClick={() => navigate(`/app/transformacion/${p.id}`)}>
              <TableCell sx={{ fontFamily: typography.fontFamilyMono }}>{p.codigo}</TableCell>
              <TableCell>
                {p.titulo}
                {p.bloqueo && <Typography variant="caption" color="warning.main" display="block">Bloqueada: {p.bloqueo.split('\n')[0]}</Typography>}
              </TableCell>
              <TableCell>{INTERVENTION_LABEL[p.intervencion] || p.intervencion}{p.modo ? ` · ${p.modo}` : ''}</TableCell>
              <TableCell><Chip size="small" label={PROPOSAL_STATUS[p.estado] || p.estado} color={p.estado === 'descartada' ? 'default' : p.estado === 'propuesta' ? 'warning' : 'success'} /></TableCell>
              <TableCell>{p.siguiente ? PROPOSAL_STATUS[p.siguiente] : '—'}</TableCell>
              <TableCell>{when(p.creada)} · {p.creada_por}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Paper>
  );
}

function KpiCompare({ base, target, measured }: { base: Record<string, unknown>; target: Record<string, unknown>; measured?: Record<string, unknown> }) {
  const before = (measured?.antes as Record<string, unknown>) || {};
  const after = (measured?.despues as Record<string, unknown>) || {};
  const keys = Array.from(new Set([...Object.keys(base), ...Object.keys(target), ...Object.keys(after)])).filter((k) => k !== 'casos');
  if (!keys.length) return <Typography variant="body2" color="text.secondary">Sin indicadores.</Typography>;
  const fmt = (v: unknown) => (v === undefined || v === null ? '—' : typeof v === 'number' && v <= 1 && v >= 0 && !Number.isInteger(v) && String(v).length < 6 ? String(v) : String(v));
  return (
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>Indicador</TableCell><TableCell align="right">Base</TableCell><TableCell align="right">Objetivo</TableCell>
          {measured && <><TableCell align="right">Antes</TableCell><TableCell align="right">Después</TableCell></>}
        </TableRow>
      </TableHead>
      <TableBody>
        {keys.map((k) => (
          <TableRow key={k}>
            <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: 12 }}>{k}</TableCell>
            <TableCell align="right">{fmt(base[k])}</TableCell>
            <TableCell align="right">{fmt(target[k])}</TableCell>
            {measured && <><TableCell align="right">{fmt(before[k])}</TableCell><TableCell align="right">{fmt(after[k])}</TableCell></>}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function ProposalDetail({ id }: { id: string }) {
  const canEdit = useCanEdit();
  const [p, setP] = useState<Proposal | null>(null);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [note, setNote] = useState('');
  const [force, setForce] = useState(false);
  const [payloadText, setPayloadText] = useState('');
  const [diff, setDiff] = useState<Record<string, unknown> | null>(null);
  const [discardOpen, setDiscardOpen] = useState(false);
  const [reason, setReason] = useState('');

  const reload = useCallback(() => {
    spiderApi.proposal(id).then((x) => {
      setP(x);
      setPayloadText(JSON.stringify(x.payload || {}, null, 2));
      if (x.modo === 'ampliar') spiderApi.diff(id).then(setDiff).catch(() => setDiff(null));
    }).catch((e) => setError(errorMessage(e)));
  }, [id]);
  useEffect(() => {
    reload();
  }, [reload]);

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    setError('');
    try {
      await fn();
      setInfo(ok);
      setNote('');
      setForce(false);
      reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  if (!p) return <PageShell><LinearProgress /></PageShell>;
  const flowIndex = p.flujo.indexOf(p.estado);
  const replays = (p.evaluaciones || []).filter((e) => e.tipo === 'replay');
  const lastReplay = replays[0];
  return (
    <PageShell>
      <Button component={RouterLink} to="/app/transformacion" startIcon={<ArrowBackIcon />} size="small" sx={{ mb: 1 }}>Propuestas</Button>
      <PageHeader
        eyebrow={`${p.codigo} · ${INTERVENTION_LABEL[p.intervencion] || p.intervencion}${p.modo ? ` · ${p.modo}` : ''}`}
        title={p.titulo}
        subtitle={`Creada ${when(p.creada)} por ${p.creada_por}${p.desplegada ? ` · desplegada ${when(p.desplegada)}` : ''}`}
      />
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2, whiteSpace: 'pre-line' }}>{error}</Alert>}
      {info && <Alert severity="success" onClose={() => setInfo('')} sx={{ mb: 2 }}>{info}</Alert>}
      {p.bloqueo && <Alert severity="warning" sx={{ mb: 2, whiteSpace: 'pre-line' }}>No se puede aprobar todavía:{'\n'}{p.bloqueo}</Alert>}
      <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
        {p.estado === 'descartada' ? (
          <Alert severity="info">Propuesta descartada: {p.nota}</Alert>
        ) : (
          <Stepper activeStep={flowIndex} alternativeLabel>
            {p.flujo.map((s) => <Step key={s}><StepLabel>{PROPOSAL_STATUS[s] || s}</StepLabel></Step>)}
          </Stepper>
        )}
        {canEdit && p.estado !== 'descartada' && p.siguiente && (
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ md: 'center' }} sx={{ mt: 3 }}>
            <TextField size="small" label="Nota de la decisión" value={note} onChange={(e) => setNote(e.target.value)} sx={{ flex: 1 }} />
            {p.estado !== 'propuesta' && (
              <FormControlLabel control={<Checkbox checked={force} onChange={(e) => setForce(e.target.checked)} />} label="Forzar la puerta (requiere nota)" />
            )}
            <Button variant="contained" disabled={!!p.bloqueo && p.estado === 'propuesta'}
              onClick={() => act(() => (p.estado === 'propuesta' ? spiderApi.approve(id, note) : spiderApi.advance(id, { nota: note, forzar: force })),
                `Hecho: ${PROPOSAL_STATUS[p.siguiente || ''] || p.siguiente}`)}>
              {NEXT_LABEL[p.siguiente] || `Avanzar a ${p.siguiente}`}
            </Button>
            <Button color="error" onClick={() => setDiscardOpen(true)}>Descartar</Button>
          </Stack>
        )}
        {p.estado === 'replay' && (
          <Alert severity="info" sx={{ mt: 2 }}>
            Lanza el replay: el agente borrador decide sobre casos históricos (sin ejecutar herramientas) y se compara con lo que hicieron las personas. Para pasar a sombra hace falta un replay «apto».
          </Alert>
        )}
        {p.estado === 'sombra' && (
          <Alert severity="info" sx={{ mt: 2 }}>
            El agente trabaja en expedientes con revisión de cada resultado (Mi trabajo → Expedientes → Supervisión en sombra). Para subir a HITL hacen falta resultados revisados y una aceptación sostenida.
          </Alert>
        )}
      </Paper>
      <Grid container spacing={2}>
        <Grid item xs={12} md={6}>
          <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Indicadores</Typography>
            <KpiCompare base={p.kpis_base} target={p.kpis_objetivo} measured={p.kpis_medidos?.disponible !== undefined ? p.kpis_medidos : undefined} />
            {canEdit && p.desplegada && (
              <Button size="small" sx={{ mt: 1 }} onClick={() => act(() => spiderApi.measure(id), 'Impacto recalculado')}>Medir ahora</Button>
            )}
          </Paper>
          {p.agente_borrador && (
            <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
              <Typography variant="subtitle2">Agente borrador</Typography>
              <Typography variant="body2">
                <RouterLink to="/app/agentes" style={{ color: colors.text.primary }}>{p.agente_borrador.nombre}</RouterLink> ·{' '}
                {p.agente_borrador.estado} · {p.agente_borrador.activo ? 'activo' : 'desactivado'}
              </Typography>
              {canEdit && ['replay', 'sombra', 'hitl'].includes(p.estado) && (
                <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                  <Button size="small" variant="outlined" onClick={() => act(() => spiderApi.replay(id, 20), 'Replay lanzado: recarga en unos minutos para ver el resultado')}>Lanzar replay</Button>
                  <Button size="small" onClick={() => act(() => spiderApi.shadow(id), 'Métricas de sombra actualizadas')}>Métricas de sombra</Button>
                </Stack>
              )}
            </Paper>
          )}
          {diff && (diff as { aplica?: boolean }).aplica && (
            <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
              <Typography variant="subtitle2">Cambios sobre el agente existente</Typography>
              <Box component="pre" sx={{ fontSize: 12, fontFamily: typography.fontFamilyMono, whiteSpace: 'pre-wrap', m: 0 }}>
                {JSON.stringify(diff, null, 2)}
              </Box>
            </Paper>
          )}
          <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Evaluaciones</Typography>
            {!(p.evaluaciones || []).length && <Typography variant="body2" color="text.secondary">Sin evaluaciones.</Typography>}
            {(p.evaluaciones || []).map((e) => (
              <Box key={e.id} sx={{ mb: 1.5 }}>
                <Typography variant="body2">
                  {e.tipo} · {when(e.creada)} · {e.casos} casos · {e.aceptacion !== null ? `acuerdo ${pct(e.aceptacion)}` : ''}{' '}
                  {e.veredicto && <Chip size="small" color={e.veredicto === 'apto' ? 'success' : 'warning'} label={e.veredicto} />}
                </Typography>
                {e.nota && <Typography variant="caption" color="text.secondary">{e.nota}</Typography>}
              </Box>
            ))}
            {lastReplay && Array.isArray((lastReplay.metricas as { resultados?: unknown[] }).resultados) && (
              <Table size="small">
                <TableHead><TableRow><TableCell>Caso</TableCell><TableCell>Personas</TableCell><TableCell>Agente</TableCell><TableCell>Motivo</TableCell></TableRow></TableHead>
                <TableBody>
                  {((lastReplay.metricas as { resultados: { caso: string; esperado: string; agente: string | null; coincide: boolean; motivo: string }[] }).resultados).slice(0, 20).map((r, i) => (
                    <TableRow key={i}>
                      <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: 11 }}>{r.caso}</TableCell>
                      <TableCell>{r.esperado}</TableCell>
                      <TableCell sx={{ color: r.coincide ? colors.success.main : colors.warning.main }}>{r.agente || '—'}</TableCell>
                      <TableCell><Typography variant="caption">{r.motivo}</Typography></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Paper>
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Historial</Typography>
            {(p.historial || []).map((h, i) => (
              <Typography key={i} variant="body2">
                {when(h.en)} · {h.de ? `${PROPOSAL_STATUS[h.de] || h.de} → ` : ''}{PROPOSAL_STATUS[h.a] || h.a} · {h.por}{h.nota ? ` · ${h.nota}` : ''}
              </Typography>
            ))}
          </Paper>
        </Grid>
        <Grid item xs={12} md={6}>
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>Contrato de la propuesta</Typography>
            <TextField multiline fullWidth minRows={24} value={payloadText} onChange={(e) => setPayloadText(e.target.value)}
              InputProps={{ readOnly: !canEdit || p.estado !== 'propuesta', sx: { fontFamily: typography.fontFamilyMono, fontSize: 12 } }} />
            {canEdit && p.estado === 'propuesta' && (
              <Button sx={{ mt: 1 }} variant="outlined" onClick={() => {
                let parsed: Record<string, unknown>;
                try {
                  parsed = JSON.parse(payloadText);
                } catch {
                  setError('El contrato no es JSON válido');
                  return;
                }
                act(() => spiderApi.updateProposal(id, parsed), 'Contrato actualizado y revalidado');
              }}>Guardar contrato</Button>
            )}
          </Paper>
        </Grid>
      </Grid>
      <Dialog open={discardOpen} onClose={() => setDiscardOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Descartar {p.codigo}</DialogTitle>
        <DialogContent>
          <TextField label="Motivo" fullWidth multiline minRows={2} value={reason} onChange={(e) => setReason(e.target.value)} sx={{ mt: 1 }} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDiscardOpen(false)}>Cancelar</Button>
          <Button variant="contained" color="error" disabled={reason.trim().length < 3}
            onClick={() => { setDiscardOpen(false); act(() => spiderApi.discard(id, reason), 'Propuesta descartada'); }}>Descartar</Button>
        </DialogActions>
      </Dialog>
    </PageShell>
  );
}

function ImpactTab() {
  const navigate = useNavigate();
  const [list, setList] = useState<Proposal[] | null>(null);
  useEffect(() => {
    spiderApi.impact().then(setList).catch(() => setList([]));
  }, []);
  if (!list) return <LinearProgress />;
  if (!list.length) return <Alert severity="info">Aún no hay intervenciones desplegadas.</Alert>;
  return (
    <Stack spacing={2}>
      {list.map((p) => {
        const m = p.kpis_medidos as { disponible?: boolean; antes?: Record<string, unknown>; despues?: Record<string, unknown>; variacion?: Record<string, number> };
        return (
          <Paper key={p.id} variant="outlined" sx={{ p: 2, cursor: 'pointer' }} onClick={() => navigate(`/app/transformacion/${p.id}`)}>
            <Stack direction="row" justifyContent="space-between">
              <Typography variant="subtitle2">{p.codigo} · {p.titulo}</Typography>
              <Chip size="small" label={PROPOSAL_STATUS[p.estado] || p.estado} />
            </Stack>
            <Typography variant="caption" color="text.secondary">Desplegada {when(p.desplegada)}</Typography>
            {m?.disponible ? (
              <Stack direction="row" spacing={1} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
                {Object.entries(m.variacion || {}).map(([k, v]) => (
                  <Chip key={k} size="small" color={v < 0 ? 'success' : v > 0.2 ? 'error' : 'default'}
                    label={`${k}: ${String(m.antes?.[k] ?? '—')} → ${String(m.despues?.[k] ?? '—')} (${v > 0 ? '+' : ''}${Math.round(v * 100)} %)`} />
                ))}
              </Stack>
            ) : (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>Aún no hay casos suficientes después del despliegue.</Typography>
            )}
          </Paper>
        );
      })}
    </Stack>
  );
}
