/**
 * Mapa de procesos: tareas, acciones, esperas, aprobaciones e interacciones entre
 * personas, digital workers, herramientas y externos, con el gap de IA por paso.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Alert, Box, CircularProgress, Stack, Typography } from '@mui/material';
import { apiService } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { canEditPage } from '../utils/pagePermissions';
import { errorMessage } from '../utils/errorMessage';
import { colors, typography } from '../theme/designTokens';
import {
  CorporateButton,
  KpiStrip,
  PageHeader,
  PageShell,
  PageToolbar,
  RefreshButton,
} from '../components/ui';
import { CorporateConfirmDialog } from '../components/ui/dialog';
import { SwimlaneDiagram, SwimlaneLegend } from '../components/org/SwimlaneDiagram';
import { ProcessEditor } from '../components/org/ProcessEditor';
import {
  AgentDot,
  AlertList,
  DaraBar,
  DaraTag,
  LevelMeter,
  MonoLabel,
  SegmentBar,
  Tag,
  gapKpiItems,
} from '../components/org/orgUi';
import type { OrgChart, OrgOverview, ProcessDetail, ProcessSummary, StepKind } from '../types/org';

const STATUS_LABEL: Record<string, string> = { activo: 'Activo', borrador: 'Borrador', en_rediseno: 'En rediseño' };
const KIND_LABEL: Record<StepKind, string> = {
  inicio: 'Inicio',
  tarea: 'Tarea',
  accion: 'Sistema',
  decision: 'Decisión',
  espera: 'Espera',
  aprobacion: 'Aprobación',
  fin: 'Fin',
};

export function ProcesosPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('procesos', user, access);
  const { processId } = useParams<{ processId?: string }>();
  const navigate = useNavigate();

  const [list, setList] = useState<ProcessSummary[]>([]);
  const [detail, setDetail] = useState<ProcessDetail | null>(null);
  const [chart, setChart] = useState<OrgChart | null>(null);
  const [overview, setOverview] = useState<OrgOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedStep, setSelectedStep] = useState<string | null>(null);
  const [editor, setEditor] = useState<{ open: boolean; process: ProcessDetail | null }>({ open: false, process: null });
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [l, c, o] = await Promise.all([apiService.listProcesses(), apiService.getOrgChart(), apiService.getOrgOverview()]);
      setList(l);
      setChart(c);
      setOverview(o);
    } catch (e) {
      setError(errorMessage(e, 'No se pudieron cargar los procesos.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  // Sin proceso en la URL: el primero.
  useEffect(() => {
    if (!processId && list.length) navigate(`/app/procesos/${list[0].id}`, { replace: true });
  }, [processId, list, navigate]);

  useEffect(() => {
    if (!processId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setSelectedStep(null);
    apiService
      .getProcess(processId)
      .then((d) => !cancelled && setDetail(d))
      .catch((e) => !cancelled && setError(errorMessage(e, 'No se pudo cargar el proceso.')))
      .finally(() => !cancelled && setDetailLoading(false));
    return () => {
      cancelled = true;
    };
  }, [processId]);

  const totals = useMemo(() => {
    const t = { pasos: 0, esperas: 0, aprobaciones: 0, traspasos: 0, humano_agente: 0 };
    for (const p of list) {
      t.pasos += p.flow.pasos;
      t.esperas += p.flow.esperas;
      t.aprobaciones += p.flow.aprobaciones;
      t.traspasos += p.flow.traspasos;
      t.humano_agente += p.flow.traspasos_humano_agente;
    }
    return t;
  }, [list]);

  const remove = async () => {
    if (!detail) return;
    setDeleting(true);
    try {
      await apiService.deleteProcess(detail.id);
      setConfirmDelete(false);
      navigate('/app/procesos', { replace: true });
      await loadList();
    } catch (e) {
      setError(errorMessage(e, 'No se pudo borrar el proceso.'));
    } finally {
      setDeleting(false);
    }
  };

  const step = detail?.steps.find((s) => s.key === selectedStep) ?? null;
  const laneName = (key: string | null) => detail?.lanes.find((l) => l.key === key)?.name ?? '—';

  return (
    <PageShell>
      <PageHeader
        eyebrow="Organización"
        title="Mapa de procesos"
        subtitle="Quién hace cada paso hoy, quién debería hacerlo y cuánto falta. Personas, digital workers, herramientas y externos en el mismo mapa."
        actions={
          canEdit ? (
            <CorporateButton size="small" colorVariant="primary" onClick={() => setEditor({ open: true, process: null })}>
              Nuevo proceso
            </CorporateButton>
          ) : undefined
        }
        toolbar={
          <PageToolbar plain>
            <MonoLabel>{list.length} procesos</MonoLabel>
            <RefreshButton onClick={() => void loadList()} disabled={loading} />
          </PageToolbar>
        }
      />

      {error && <Alert severity="error" sx={{ mb: 4 }} onClose={() => setError('')}>{error}</Alert>}

      {overview && (
        <KpiStrip
          layout="grid"
          md="auto"
          items={[
            { value: totals.pasos, label: 'Pasos mapeados', extras: [`${totals.aprobaciones} aprobaciones · ${totals.esperas} esperas`] },
            { value: totals.humano_agente, label: 'Traspasos persona ↔ agente', extras: [`${totals.traspasos} traspasos en total`] },
            ...gapKpiItems(overview.procesos).slice(0, 4),
          ]}
          sx={{ mb: 8 }}
        />
      )}

      {loading && !list.length ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 12 }}>
          <CircularProgress size={28} />
        </Box>
      ) : !list.length ? (
        <Typography variant="body2" color="text.secondary" sx={{ py: 8 }}>
          Aún no hay procesos. {canEdit ? 'Crea el primero con «Nuevo proceso».' : ''}
        </Typography>
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '300px minmax(0,1fr)' }, gap: 8, alignItems: 'start' }}>
          {/* Lista */}
          <Stack spacing={2}>
            {list.map((p) => {
              const active = p.id === processId;
              const hard = p.alerts.filter((a) => a.level === 'error').length;
              return (
                <Box
                  key={p.id}
                  role="button"
                  tabIndex={0}
                  onClick={() => navigate(`/app/procesos/${p.id}`)}
                  onKeyDown={(e) => e.key === 'Enter' && navigate(`/app/procesos/${p.id}`)}
                  sx={{
                    p: 4,
                    borderRadius: '12px',
                    border: `1px solid ${active ? colors.text.primary : colors.border.subtle}`,
                    bgcolor: active ? colors.background.paper : 'transparent',
                    cursor: 'pointer',
                    '&:hover': { borderColor: active ? colors.text.primary : colors.border.strong },
                  }}
                >
                  <Stack direction="row" justifyContent="space-between" alignItems="baseline">
                    <MonoLabel sx={{ color: colors.text.primary }}>{p.code}</MonoLabel>
                    <Stack direction="row" spacing={1} alignItems="center">
                      {hard > 0 && <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: colors.accent.main }} />}
                      <MonoLabel sx={{ fontSize: '10px' }}>{p.volume_month ? `${p.volume_month}/mes` : p.frequency}</MonoLabel>
                    </Stack>
                  </Stack>
                  <Typography sx={{ fontSize: '15px', mt: 1, color: colors.text.primary }}>{p.name}</Typography>
                  <Typography variant="caption" color="text.secondary">{p.owner_title ?? 'Sin dueño'}</Typography>
                  <Box sx={{ mt: 2.5 }}>
                    <SegmentBar value={p.metrics.avance_pct} segments={16} height={4} />
                    <Stack direction="row" justifyContent="space-between" sx={{ mt: 1 }}>
                      <MonoLabel sx={{ fontSize: '10px' }}>IA {p.metrics.avance_pct == null ? '—' : `${p.metrics.avance_pct} %`}</MonoLabel>
                      <MonoLabel sx={{ fontSize: '10px' }}>
                        {p.flow.pasos} pasos · {p.metrics.con_gap} con gap
                      </MonoLabel>
                    </Stack>
                  </Box>
                </Box>
              );
            })}
          </Stack>

          {/* Detalle */}
          <Box sx={{ minWidth: 0 }}>
            {detailLoading && !detail ? (
              <Box sx={{ display: 'flex', justifyContent: 'center', py: 12 }}>
                <CircularProgress size={28} />
              </Box>
            ) : detail ? (
              <Stack spacing={8}>
                <Box>
                  <Stack direction={{ xs: 'column', md: 'row' }} justifyContent="space-between" spacing={3}>
                    <Box sx={{ minWidth: 0 }}>
                      <Stack direction="row" spacing={2} alignItems="center">
                        <MonoLabel sx={{ color: colors.text.primary }}>{detail.code}</MonoLabel>
                        <Tag tone={detail.status === 'activo' ? 'strong' : 'warning'}>{STATUS_LABEL[detail.status] ?? detail.status}</Tag>
                      </Stack>
                      <Typography sx={{ fontSize: '26px', mt: 1.5, lineHeight: 1.2 }}>{detail.name}</Typography>
                      {detail.description && (
                        <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5, maxWidth: 760 }}>
                          {detail.description}
                        </Typography>
                      )}
                    </Box>
                    {canEdit && (
                      <Stack direction="row" spacing={2} sx={{ flexShrink: 0 }}>
                        <CorporateButton size="small" variant="outlined" onClick={() => setEditor({ open: true, process: detail })}>
                          Editar proceso
                        </CorporateButton>
                        <CorporateButton size="small" colorVariant="destructiveFilled" onClick={() => setConfirmDelete(true)}>
                          Borrar
                        </CorporateButton>
                      </Stack>
                    )}
                  </Stack>
                  <Box
                    sx={{
                      display: 'grid',
                      gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, minmax(0,1fr))' },
                      gap: 4,
                      mt: 5,
                      pt: 4,
                      borderTop: `1px solid ${colors.border.subtle}`,
                    }}
                  >
                    <Fact label="Disparador" value={detail.trigger} />
                    <Fact label="Dueño" value={detail.owner_title} />
                    <Fact label="Frecuencia · volumen" value={[detail.frequency, detail.volume_month ? `${detail.volume_month} casos/mes` : null].filter(Boolean).join(' · ')} />
                    <Fact
                      label="Flujo"
                      value={[
                        plural(detail.flow.pasos, 'paso', 'pasos'),
                        plural(detail.flow.decisiones, 'decisión', 'decisiones'),
                        plural(detail.flow.aprobaciones, 'aprobación', 'aprobaciones'),
                        plural(detail.flow.esperas, 'espera', 'esperas'),
                        plural(detail.flow.traspasos_humano_agente, 'traspaso persona↔agente', 'traspasos persona↔agente'),
                      ].join(' · ')}
                    />
                  </Box>
                </Box>

                <Box>
                  <SwimlaneDiagram process={detail} selectedKey={selectedStep} onSelect={(k) => setSelectedStep(k === selectedStep ? null : k)} />
                  <Box sx={{ mt: 3 }}>
                    <SwimlaneLegend />
                  </Box>
                </Box>

                {step && (
                  <Box sx={{ border: `1px solid ${colors.border.strong}`, borderRadius: '12px', p: 5 }}>
                    <Stack direction="row" justifyContent="space-between" alignItems="baseline">
                      <MonoLabel>{KIND_LABEL[step.kind]} · {laneName(step.lane_key)}</MonoLabel>
                      <CorporateButton size="small" variant="text" onClick={() => setSelectedStep(null)}>
                        Cerrar
                      </CorporateButton>
                    </Stack>
                    <Typography sx={{ fontSize: '18px', mt: 1 }}>{step.name}</Typography>
                    {step.description && (
                      <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>{step.description}</Typography>
                    )}
                    <Stack direction="row" spacing={6} sx={{ mt: 4 }} flexWrap="wrap" useFlexGap>
                      <Fact label="DARA" value={<DaraTag dara={step.dara} />} />
                      {step.eval && <Fact label="Autonomía" value={<LevelMeter current={step.current_level} target={step.target_level} showLabel />} />}
                      <Fact
                        label="Digital worker"
                        value={
                          step.agent ? (
                            <AgentDot name={`${step.agent.name}${step.agent_from_lane ? ' (carril)' : ''}`} relation="responsable" />
                          ) : step.eval?.needs_dw ? (
                            <Tag tone="alert">Por construir</Tag>
                          ) : (
                            '—'
                          )
                        }
                      />
                      <Fact label="SLA" value={step.sla} />
                      <Fact label="Herramientas" value={step.tools.join(', ')} />
                    </Stack>
                  </Box>
                )}

                {/* Tabla de pasos */}
                <Box sx={{ overflowX: 'auto' }}>
                  <Box sx={{ minWidth: 880 }}>
                    <Box sx={{ ...rowSx, borderBottom: `1px solid ${colors.border.strong}`, py: 2 }}>
                      <MonoLabel>#</MonoLabel>
                      <MonoLabel>Paso</MonoLabel>
                      <MonoLabel>Carril</MonoLabel>
                      <MonoLabel>DARA</MonoLabel>
                      <MonoLabel>Hoy → objetivo</MonoLabel>
                      <MonoLabel>Digital worker</MonoLabel>
                      <MonoLabel>SLA</MonoLabel>
                    </Box>
                    {detail.steps.map((s, i) => (
                      <Box
                        key={s.key}
                        onClick={() => setSelectedStep(s.key === selectedStep ? null : s.key)}
                        sx={{
                          ...rowSx,
                          py: 2.5,
                          borderBottom: `1px solid ${colors.border.subtle}`,
                          cursor: 'pointer',
                          bgcolor: s.key === selectedStep ? colors.background.secondary : 'transparent',
                          '&:hover': { bgcolor: colors.background.secondary },
                        }}
                      >
                        <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '12px', color: colors.text.secondary }}>
                          {String(i + 1).padStart(2, '0')}
                        </Typography>
                        <Box sx={{ minWidth: 0 }}>
                          <Typography
                            variant="body2"
                            sx={{
                              color: s.dara === 'abandonar' ? colors.text.disabled : colors.text.primary,
                              textDecoration: s.dara === 'abandonar' ? 'line-through' : 'none',
                            }}
                          >
                            {s.name}
                          </Typography>
                          <MonoLabel sx={{ fontSize: '10px' }}>{KIND_LABEL[s.kind]}</MonoLabel>
                        </Box>
                        <Typography variant="body2" color="text.secondary" noWrap>{laneName(s.lane_key)}</Typography>
                        <Box>{s.eval ? <DaraTag dara={s.dara} /> : null}</Box>
                        <Box>{s.eval && s.dara !== 'abandonar' ? <LevelMeter current={s.current_level} target={s.target_level} /> : null}</Box>
                        <Box sx={{ minWidth: 0 }}>
                          {s.agent ? (
                            <AgentDot name={s.agent.name} relation="responsable" dim={s.agent_from_lane} />
                          ) : s.eval?.needs_dw ? (
                            <Tag tone="alert">Por construir</Tag>
                          ) : null}
                        </Box>
                        <Typography variant="body2" color="text.secondary" noWrap>{s.sla ?? ''}</Typography>
                      </Box>
                    ))}
                  </Box>
                </Box>

                <Stack direction={{ xs: 'column', xl: 'row' }} spacing={10}>
                  <Box sx={{ flex: 1 }}>
                    <MonoLabel sx={{ color: colors.text.primary }}>Decisiones DARA del proceso</MonoLabel>
                    <Box sx={{ mt: 3 }}>
                      <DaraBar porDara={detail.metrics.por_dara} />
                    </Box>
                    <Box sx={{ mt: 5 }}>
                      <MonoLabel>Avance hacia el objetivo IA</MonoLabel>
                      <Box sx={{ mt: 1.5 }}>
                        <SegmentBar value={detail.metrics.avance_pct} />
                      </Box>
                      <MonoLabel sx={{ display: 'block', mt: 1, color: colors.text.primary }}>
                        {detail.metrics.avance_pct == null ? '—' : `${detail.metrics.avance_pct} %`} · nivel medio{' '}
                        {detail.metrics.nivel_actual ?? '—'} → {detail.metrics.nivel_objetivo ?? '—'}
                      </MonoLabel>
                    </Box>
                  </Box>
                  <Box sx={{ flex: 1.4 }}>
                    <MonoLabel sx={{ color: colors.text.primary }}>Alertas · {detail.alerts.length}</MonoLabel>
                    <Box sx={{ mt: 1 }}>
                      <AlertList alerts={detail.alerts} empty="Sin alertas en este proceso." />
                    </Box>
                  </Box>
                </Stack>
              </Stack>
            ) : null}
          </Box>
        </Box>
      )}

      {chart && (
        <ProcessEditor
          open={editor.open}
          process={editor.process}
          positions={chart.positions}
          units={chart.units}
          agents={chart.agents}
          onClose={() => setEditor({ open: false, process: null })}
          onSaved={(p) => {
            setEditor({ open: false, process: null });
            setDetail(p);
            navigate(`/app/procesos/${p.id}`);
            void loadList();
          }}
        />
      )}

      <CorporateConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Borrar proceso"
        confirmLabel="Borrar"
        onConfirm={remove}
        loading={deleting}
        intent="delete"
      >
        ¿Borrar «{detail?.name}» y todos sus pasos?
      </CorporateConfirmDialog>
    </PageShell>
  );
}

function plural(n: number, one: string, many: string) {
  return `${n} ${n === 1 ? one : many}`;
}

const rowSx = {
  display: 'grid',
  gridTemplateColumns: '32px minmax(220px,1.6fr) minmax(140px,1fr) 104px 112px minmax(160px,1fr) 110px',
  gap: 3,
  alignItems: 'center',
};

function Fact({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <MonoLabel>{label}</MonoLabel>
      <Box sx={{ mt: 1, fontSize: '14px', color: colors.text.primary }}>
        {value === null || value === undefined || value === '' ? <Typography variant="body2" color="text.secondary">—</Typography> : value}
      </Box>
    </Box>
  );
}
