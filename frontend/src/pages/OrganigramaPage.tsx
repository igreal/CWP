/**
 * Organigrama híbrido (CWM §17): personas, puestos con su job description, jerarquía,
 * digital workers asociados a cada persona y gap de implantación de IA.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, MenuItem, Stack, Typography } from '@mui/material';
import { apiService } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { canEditPage } from '../utils/pagePermissions';
import { errorMessage } from '../utils/errorMessage';
import { colors } from '../theme/designTokens';
import {
  CorporateButton,
  KpiStrip,
  PageHeader,
  PageShell,
  PageToolbar,
  RefreshButton,
} from '../components/ui';
import { OrgTree } from '../components/org/OrgTree';
import { PositionDrawer } from '../components/org/PositionDrawer';
import { PersonDialog, UnitDialog, unitDepthList } from '../components/org/OrgDialogs';
import {
  AgentDot,
  AlertList,
  DaraBar,
  MonoLabel,
  OrgField,
  SegmentBar,
  Tag,
  gapKpiItems,
} from '../components/org/orgUi';
import type { OrgAlert, OrgChart, OrgOverview, OrgPersonOut, OrgUnitOut } from '../types/org';

type View = 'jerarquia' | 'unidades' | 'dw' | 'alertas';

const VIEWS: Array<{ key: View; label: string }> = [
  { key: 'jerarquia', label: 'Jerarquía' },
  { key: 'unidades', label: 'Unidades y gap' },
  { key: 'dw', label: 'Digital workers' },
  { key: 'alertas', label: 'Alertas' },
];

export function OrganigramaPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('organigrama', user, access);
  const navigate = useNavigate();

  const [chart, setChart] = useState<OrgChart | null>(null);
  const [overview, setOverview] = useState<OrgOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [view, setView] = useState<View>('jerarquia');
  const [unitFilter, setUnitFilter] = useState('');

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [creatingPosition, setCreatingPosition] = useState(false);
  const [unitDialog, setUnitDialog] = useState<{ open: boolean; unit: OrgUnitOut | null }>({ open: false, unit: null });
  const [personDialog, setPersonDialog] = useState<{
    open: boolean;
    person: (OrgPersonOut & { position_id?: string | null }) | null;
    positionId: string | null;
  }>({ open: false, person: null, positionId: null });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [c, o] = await Promise.all([apiService.getOrgChart(), apiService.getOrgOverview()]);
      setChart(c);
      setOverview(o);
    } catch (e) {
      setError(errorMessage(e, 'No se pudo cargar el organigrama.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const selected = chart?.positions.find((p) => p.id === selectedId) ?? null;

  const highlight = useMemo(() => {
    if (!unitFilter || !chart) return null;
    const ids = new Set<string>([unitFilter]);
    let grew = true;
    while (grew) {
      grew = false;
      for (const u of chart.units) {
        if (u.parent_id && ids.has(u.parent_id) && !ids.has(u.id)) {
          ids.add(u.id);
          grew = true;
        }
      }
    }
    return ids;
  }, [unitFilter, chart]);

  const onAlert = (a: OrgAlert) => {
    if (a.ref.type === 'position') setSelectedId(a.ref.id);
    else if (a.ref.type === 'process') navigate(`/app/procesos/${a.ref.id}`);
    else if (a.ref.type === 'agent') setView('dw');
  };

  const totals = chart?.totals;
  const g = overview?.global;
  const alertsCount = overview?.alerts.length ?? 0;

  return (
    <PageShell>
      <PageHeader
        eyebrow="Organización"
        title="Organigrama híbrido"
        subtitle="Personas, puestos y digital workers con la misma notación. El gap mide cuánto falta del trabajo que se ha decidido llevar a IA."
        actions={
          canEdit ? (
            <>
              <CorporateButton size="small" variant="outlined" onClick={() => setUnitDialog({ open: true, unit: null })}>
                Nueva unidad
              </CorporateButton>
              <CorporateButton size="small" variant="outlined" onClick={() => setPersonDialog({ open: true, person: null, positionId: null })}>
                Nueva persona
              </CorporateButton>
              <CorporateButton
                size="small"
                colorVariant="primary"
                onClick={() => {
                  setSelectedId(null);
                  setCreatingPosition(true);
                }}
              >
                Nuevo puesto
              </CorporateButton>
            </>
          ) : undefined
        }
        toolbar={
          <PageToolbar plain>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              {VIEWS.map((v) => (
                <CorporateButton
                  key={v.key}
                  size="small"
                  colorVariant="filterPreset"
                  filterPresetActive={view === v.key}
                  onClick={() => setView(v.key)}
                >
                  {v.key === 'alertas' && alertsCount ? `${v.label} · ${alertsCount}` : v.label}
                </CorporateButton>
              ))}
            </Stack>
            <Stack direction="row" spacing={2} alignItems="center">
              {view === 'jerarquia' && chart && (
                <OrgField
                  select
                  size="small"
                  label="Resaltar unidad"
                  value={unitFilter}
                  onChange={(e) => setUnitFilter(e.target.value)}
                  sx={{ minWidth: 220 }}
                  SelectProps={{ displayEmpty: true }}
                  InputLabelProps={{ shrink: true }}
                >
                  <MenuItem value="">Toda la organización</MenuItem>
                  {unitDepthList(chart.units).map((u) => (
                    <MenuItem key={u.id} value={u.id}>{`${'   '.repeat(u.depth)}${u.name}`}</MenuItem>
                  ))}
                </OrgField>
              )}
              <RefreshButton onClick={() => void load()} disabled={loading} />
            </Stack>
          </PageToolbar>
        }
      />

      {error && <Alert severity="error" sx={{ mb: 4 }}>{error}</Alert>}

      {totals && g && (
        <KpiStrip
          layout="grid"
          md="auto"
          items={[
            { value: totals.personas, label: 'Personas', extras: [`${totals.puestos} puestos · ${totals.vacantes} vacantes`] },
            {
              value: totals.digital_workers,
              label: 'Digital workers',
              extras: [`${totals.dw_asignados} con responsable humano`],
              valueColor: totals.dw_asignados < totals.digital_workers ? colors.accent.light : undefined,
            },
            ...gapKpiItems(g).slice(0, 4),
          ]}
          sx={{ mb: 8 }}
        />
      )}

      {chart && view === 'jerarquia' && (
        <OrgTree
          positions={chart.positions}
          units={chart.units}
          highlightUnitIds={highlight}
          selectedId={selectedId}
          onSelect={(p) => {
            setCreatingPosition(false);
            setSelectedId(p.id);
          }}
        />
      )}

      {chart && overview && view === 'unidades' && (
        <UnitsView chart={chart} overview={overview} canEdit={canEdit} onEdit={(u) => setUnitDialog({ open: true, unit: u })} />
      )}

      {chart && view === 'dw' && <DigitalWorkersView chart={chart} overview={overview} onSelectPosition={setSelectedId} />}

      {overview && view === 'alertas' && (
        <Box sx={{ maxWidth: 960 }}>
          <AlertList alerts={overview.alerts} onSelect={onAlert} empty="Sin alertas: el organigrama cumple las reglas CWM." />
        </Box>
      )}

      {chart && (
        <PositionDrawer
          open={Boolean(selected) || creatingPosition}
          position={creatingPosition ? null : selected}
          creating={creatingPosition}
          positions={chart.positions}
          units={chart.units}
          agents={chart.agents}
          canEdit={canEdit}
          onClose={() => {
            setSelectedId(null);
            setCreatingPosition(false);
          }}
          onSaved={(id) => {
            setCreatingPosition(false);
            if (id) setSelectedId(id);
            void load();
          }}
          onEditPerson={(person, positionId) => {
            setPersonDialog({ open: true, person: person ? { ...person, position_id: positionId } : null, positionId });
          }}
          onSelectPosition={(id) => {
            setCreatingPosition(false);
            setSelectedId(id);
          }}
        />
      )}

      {chart && (
        <>
          <UnitDialog
            open={unitDialog.open}
            unit={unitDialog.unit}
            units={chart.units}
            onClose={() => setUnitDialog({ open: false, unit: null })}
            onSaved={() => {
              setUnitDialog({ open: false, unit: null });
              void load();
            }}
          />
          <PersonDialog
            open={personDialog.open}
            person={personDialog.person}
            defaultPositionId={personDialog.positionId}
            positions={chart.positions}
            agents={chart.agents}
            onClose={() => setPersonDialog({ open: false, person: null, positionId: null })}
            onSaved={() => {
              setPersonDialog({ open: false, person: null, positionId: null });
              void load();
            }}
          />
        </>
      )}
    </PageShell>
  );
}

// ─────────────────────────── Unidades y gap ───────────────────────────

const gridHeadSx = {
  display: 'grid',
  gap: 3,
  py: 2,
  borderBottom: `1px solid ${colors.border.strong}`,
  alignItems: 'end',
};

function UnitsView({
  chart,
  overview,
  canEdit,
  onEdit,
}: {
  chart: OrgChart;
  overview: OrgOverview;
  canEdit: boolean;
  onEdit: (u: OrgUnitOut) => void;
}) {
  const cols = 'minmax(220px,1.4fr) 80px 64px minmax(160px,1fr) 120px 72px 96px';
  const rows = unitDepthList(chart.units);
  return (
    <Stack spacing={10}>
      <Box sx={{ overflowX: 'auto' }}>
        <Box sx={{ minWidth: 900 }}>
          <Box sx={{ ...gridHeadSx, gridTemplateColumns: cols }}>
            <MonoLabel>Unidad</MonoLabel>
            <MonoLabel>Personas</MonoLabel>
            <MonoLabel>DW</MonoLabel>
            <MonoLabel>Avance IA</MonoLabel>
            <MonoLabel>Nivel hoy → obj.</MonoLabel>
            <MonoLabel>Gap</MonoLabel>
            <MonoLabel>DW por construir</MonoLabel>
          </Box>
          {rows.map((u) => (
            <Box
              key={u.id}
              onClick={canEdit ? () => onEdit(u) : undefined}
              sx={{
                display: 'grid',
                gridTemplateColumns: cols,
                gap: 3,
                py: 3,
                borderBottom: `1px solid ${colors.border.subtle}`,
                alignItems: 'center',
                cursor: canEdit ? 'pointer' : 'default',
                '&:hover': canEdit ? { bgcolor: colors.background.secondary } : undefined,
              }}
            >
              <Box sx={{ pl: u.depth * 5, minWidth: 0 }}>
                <Typography variant="body2" sx={{ color: colors.text.primary }}>{u.name}</Typography>
                <MonoLabel sx={{ fontSize: '10px' }}>{u.kind}</MonoLabel>
              </Box>
              <Typography sx={numSx}>{u.personas}</Typography>
              <Typography sx={numSx}>{u.digital_workers}</Typography>
              <Stack spacing={1}>
                <SegmentBar value={u.metrics.avance_pct} segments={16} height={5} />
                <MonoLabel sx={{ fontSize: '10px' }}>{u.metrics.avance_pct == null ? '—' : `${u.metrics.avance_pct} %`}</MonoLabel>
              </Stack>
              <Typography sx={numSx}>
                {u.metrics.nivel_actual ?? '—'} → {u.metrics.nivel_objetivo ?? '—'}
              </Typography>
              <Typography sx={numSx}>{u.metrics.con_gap}</Typography>
              <Typography sx={{ ...numSx, color: u.metrics.dw_por_construir ? colors.accent.light : colors.text.secondary }}>
                {u.metrics.dw_por_construir}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>

      <Stack direction={{ xs: 'column', lg: 'row' }} spacing={10}>
        <Box sx={{ flex: 1 }}>
          <MonoLabel sx={{ color: colors.text.primary }}>Decisiones DARA · puestos</MonoLabel>
          <Box sx={{ mt: 3 }}>
            <DaraBar porDara={overview.puestos.por_dara} />
          </Box>
        </Box>
        <Box sx={{ flex: 1 }}>
          <MonoLabel sx={{ color: colors.text.primary }}>Decisiones DARA · procesos</MonoLabel>
          <Box sx={{ mt: 3 }}>
            <DaraBar porDara={overview.procesos.por_dara} />
          </Box>
        </Box>
      </Stack>
    </Stack>
  );
}

const numSx = { fontFamily: '"Space Mono", monospace', fontSize: '14px', color: colors.text.primary };

// ─────────────────────────── Digital workers ───────────────────────────

function DigitalWorkersView({
  chart,
  overview,
  onSelectPosition,
}: {
  chart: OrgChart;
  overview: OrgOverview | null;
  onSelectPosition: (id: string) => void;
}) {
  const coverage = useMemo(() => {
    const map = new Map<string, Array<{ positionId: string; title: string; text: string }>>();
    for (const p of chart.positions) {
      for (const r of p.responsibilities) {
        if (!r.agent_id) continue;
        map.set(r.agent_id, [...(map.get(r.agent_id) ?? []), { positionId: p.id, title: p.title, text: r.text }]);
      }
    }
    return map;
  }, [chart]);

  const toBuild = (overview?.alerts ?? []).filter((a) => a.rule === 'dw_por_construir');
  const cols = 'minmax(220px,1fr) 110px minmax(180px,1fr) minmax(260px,1.4fr)';

  return (
    <Stack spacing={10}>
      <Box sx={{ overflowX: 'auto' }}>
        <Box sx={{ minWidth: 860 }}>
          <Box sx={{ ...gridHeadSx, gridTemplateColumns: cols }}>
            <MonoLabel>Digital worker</MonoLabel>
            <MonoLabel>Estado</MonoLabel>
            <MonoLabel>Personas</MonoLabel>
            <MonoLabel>Responsabilidades que cubre</MonoLabel>
          </Box>
          {chart.agents.map((a) => {
            const owners = a.people.filter((p) => p.relation === 'responsable');
            const users = a.people.filter((p) => p.relation === 'usa');
            const cov = coverage.get(a.id) ?? [];
            return (
              <Box
                key={a.id}
                sx={{ display: 'grid', gridTemplateColumns: cols, gap: 3, py: 3, borderBottom: `1px solid ${colors.border.subtle}`, alignItems: 'start' }}
              >
                <Box sx={{ minWidth: 0 }}>
                  <AgentDot name={a.name} relation="responsable" />
                  <MonoLabel sx={{ fontSize: '10px', ml: '14px' }}>{a.slug}</MonoLabel>
                </Box>
                <Box>
                  <Tag tone={a.status === 'archivado' ? 'neutral' : a.status === 'prototipo' ? 'warning' : 'strong'}>{a.status}</Tag>
                </Box>
                <Box>
                  {owners.length ? (
                    owners.map((o) => (
                      <Typography key={o.person_id} variant="body2" sx={{ color: colors.text.primary }}>
                        {o.name} <MonoLabel sx={{ fontSize: '10px' }}>responsable</MonoLabel>
                      </Typography>
                    ))
                  ) : (
                    <Tag tone="alert">Sin responsable</Tag>
                  )}
                  {users.length > 0 && (
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
                      Lo usan: {users.map((u) => u.name).join(', ')}
                    </Typography>
                  )}
                </Box>
                <Stack spacing={0.75}>
                  {cov.length ? (
                    cov.map((c, i) => (
                      <Box key={i} component="button" onClick={() => onSelectPosition(c.positionId)} sx={rowLinkSx}>
                        <Typography component="span" variant="body2" sx={{ color: colors.text.primary }}>{c.text}</Typography>
                        <MonoLabel sx={{ fontSize: '10px', ml: 1.5 }}>{c.title}</MonoLabel>
                      </Box>
                    ))
                  ) : (
                    <Typography variant="body2" color="text.secondary">No cubre responsabilidades descritas.</Typography>
                  )}
                </Stack>
              </Box>
            );
          })}
        </Box>
      </Box>

      <Box sx={{ maxWidth: 960 }}>
        <MonoLabel sx={{ color: colors.text.primary }}>Digital workers por construir · {toBuild.length}</MonoLabel>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1, mb: 3 }}>
          Trabajo que se ha decidido delegar a un agente (objetivo sombra o superior) y que todavía no tiene digital worker asignado.
        </Typography>
        <AlertList
          alerts={toBuild}
          onSelect={(a) => a.ref.type === 'position' && onSelectPosition(a.ref.id)}
          empty="Todo el trabajo delegado tiene digital worker asignado."
        />
      </Box>
    </Stack>
  );
}

const rowLinkSx = {
  display: 'block',
  textAlign: 'left' as const,
  background: 'none',
  border: 'none',
  p: 0,
  font: 'inherit',
  cursor: 'pointer',
  '&:hover span:first-of-type': { textDecoration: 'underline' },
};
