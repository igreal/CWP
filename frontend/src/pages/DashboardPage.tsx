import { useCallback, useEffect, useState } from 'react';
import AssessmentOutlinedIcon from '@mui/icons-material/AssessmentOutlined';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import {
  Alert,
  Box,
  CircularProgress,
  Collapse,
  Stack,
  TableCell,
  TableRow,
  Typography,
} from '@mui/material';
import { apiService } from '../services/api';
import { DashboardSummary } from '../types/platform';
import { EMPTY_DASHBOARD_OPS, EMPTY_DASHBOARD_USAGE } from '../utils/dashboardSummary';
import {
  CorporateButton,
  CorporateTable,
  EmptyState,
  PageHeader,
  PageShell,
  PageToolbar,
  RefreshButton,
} from '../components/ui';
import { AreaChart, BarList, Donut, Sparkline } from '../components/charts/Charts';
import { useCountUp } from '../hooks/useCountUp';
import { colors, fx, typeScale, typography } from '../theme/designTokens';
import { pageContentAreaSx } from '../theme/surfaceStyles';

type PeriodOption = { key: string; days: number; period: 'rolling' | 'month'; label: string };

const PERIODS: PeriodOption[] = [
  { key: '1d', days: 1, period: 'rolling', label: 'Hoy' },
  { key: '7d', days: 7, period: 'rolling', label: '7 días' },
  { key: '30d', days: 30, period: 'rolling', label: '30 días' },
  { key: 'month', days: 30, period: 'month', label: 'Mes en curso' },
];

function periodLabel(summary: DashboardSummary) {
  if (summary.period === 'month') {
    return summary.period_start ? `Desde ${summary.period_start.split('-').reverse().join('/')}` : 'Mes en curso';
  }
  return PERIODS.find((p) => p.period === 'rolling' && p.days === summary.period_days)?.label ?? '';
}

function formatMoney(value: number, currency: string) {
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency: currency || 'USD',
    maximumFractionDigits: value >= 1 ? 2 : 4,
  }).format(value);
}

function formatInt(value: number) {
  return new Intl.NumberFormat('es-ES').format(value);
}

function formatPct(value: number | null) {
  if (value == null) return '—';
  return `${Math.round(value * 100)} %`;
}

const shortDate = (d: string) => d.slice(5).split('-').reverse().join('/');

/** Panel con cabecera monoespaciada y cuerpo colapsable (mostrar/ocultar). */
function Panel({
  title,
  action,
  collapsible = false,
  defaultOpen = true,
  children,
}: {
  title: React.ReactNode;
  action?: React.ReactNode;
  collapsible?: boolean;
  defaultOpen?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Box
      sx={{
        border: `1px solid ${colors.border.subtle}`,
        borderRadius: '12px',
        bgcolor: colors.background.paper,
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        minWidth: 0,
        animation: 'cwp-fade-up 320ms cubic-bezier(0.16,1,0.3,1) both',
      }}
    >
      <Box
        onClick={collapsible ? () => setOpen((v) => !v) : undefined}
        sx={{
          px: 2,
          py: 1.25,
          display: 'flex',
          alignItems: 'center',
          gap: 1,
          borderBottom: `1px solid ${colors.border.subtle}`,
          minHeight: 44,
          cursor: collapsible ? 'pointer' : 'default',
          userSelect: 'none',
        }}
      >
        <Typography
          sx={{
            fontFamily: typography.fontFamilyMono,
            fontSize: '10.5px',
            letterSpacing: '0.1em',
            textTransform: 'uppercase',
            color: 'text.secondary',
            fontWeight: 600,
          }}
        >
          {title}
        </Typography>
        <Box sx={{ ml: 'auto', display: 'flex', gap: 1, alignItems: 'center' }}>{action}</Box>
        {collapsible && (
          <ExpandMoreIcon
            sx={{
              fontSize: 18,
              color: 'text.secondary',
              transform: open ? 'rotate(180deg)' : 'none',
              transition: `transform ${fx.duration.base}ms ${fx.ease}`,
            }}
          />
        )}
      </Box>
      <Collapse in={open} sx={{ minHeight: 0 }}>
        <Box sx={{ p: 2 }}>{children}</Box>
      </Collapse>
    </Box>
  );
}

function KpiCard({
  value,
  label,
  hint,
  spark,
  intent,
}: {
  value: React.ReactNode;
  label: string;
  hint?: string;
  spark?: number[];
  intent?: 'ok' | 'warn' | 'error';
}) {
  const intentColor = intent === 'error' ? colors.error.main : intent === 'warn' ? colors.warning.main : undefined;
  return (
    <Box
      sx={{
        border: `1px solid ${colors.border.subtle}`,
        borderRadius: '12px',
        bgcolor: colors.background.paper,
        px: 2,
        py: 1.5,
        display: 'flex',
        flexDirection: 'column',
        gap: 0.5,
        minWidth: 0,
        transition: `border-color ${fx.duration.fast}ms ease-out, box-shadow ${fx.duration.fast}ms ease-out`,
        '&:hover': { borderColor: colors.border.strong },
      }}
    >
      <Typography
        sx={{
          fontFamily: typography.fontFamilyMono,
          fontSize: '10px',
          letterSpacing: '0.1em',
          textTransform: 'uppercase',
          color: 'text.secondary',
        }}
      >
        {label}
      </Typography>
      <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: 1.5, minWidth: 0 }}>
        <Typography
          sx={{
            fontSize: typeScale.title,
            lineHeight: 1.1,
            fontWeight: 500,
            color: intentColor ?? colors.text.primary,
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {value}
        </Typography>
        {spark && spark.length > 1 && (
          <Box sx={{ ml: 'auto', flexShrink: 0, opacity: 0.9 }}>
            <Sparkline data={spark} width={96} height={26} color={intentColor ?? colors.text.secondary} />
          </Box>
        )}
      </Box>
      {hint && (
        <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary' }} noWrap title={hint}>
          {hint}
        </Typography>
      )}
    </Box>
  );
}

/** Cifra con count-up al cambiar. */
function AnimatedMoney({ value, currency }: { value: number; currency: string }) {
  const v = useCountUp(value);
  return <>{formatMoney(v, currency)}</>;
}
function AnimatedInt({ value }: { value: number }) {
  const v = useCountUp(value);
  return <>{formatInt(Math.round(v))}</>;
}

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [periodKey, setPeriodKey] = useState('7d');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [metric, setMetric] = useState<'calls' | 'cost'>('calls');

  const load = useCallback((key: string) => {
    const option = PERIODS.find((p) => p.key === key) ?? PERIODS[1];
    setLoading(true);
    setError('');
    apiService
      .getDashboardSummary({ days: option.days, period: option.period })
      .then(setSummary)
      .catch(() => setError('No se pudo cargar el centro de mando.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load(periodKey);
  }, [periodKey, load]);

  const usage = summary?.usage ?? EMPTY_DASHBOARD_USAGE;
  const ops = summary?.ops ?? EMPTY_DASHBOARD_OPS;
  const byAgent = summary?.by_agent ?? [];
  const byModel = summary?.by_model ?? [];
  const daily = summary?.daily ?? [];
  const currency = usage.currency || 'USD';

  const dailyCalls = daily.map((p) => p.llm_calls);
  const dailyCost = daily.map((p) => p.estimated_cost);
  const failures = ops.cycles_failed + ops.cycles_escalated;

  return (
    <PageShell>
      <PageHeader
        eyebrow="Supervisión"
        title="Centro de mando"
        subtitle="Consumo LLM, coste estimado y salud operativa de los agentes."
        toolbar={
          <PageToolbar plain>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              {PERIODS.map((period) => (
                <CorporateButton
                  key={period.key}
                  colorVariant="filterPreset"
                  filterPresetActive={periodKey === period.key}
                  size="small"
                  onClick={() => setPeriodKey(period.key)}
                >
                  {period.label}
                </CorporateButton>
              ))}
            </Stack>
            <RefreshButton onClick={() => load(periodKey)} disabled={loading} />
          </PageToolbar>
        }
      />
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {summary && summary.usage.unpriced_calls > 0 && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          {formatInt(summary.usage.unpriced_calls)} llamadas sin tarifa en el catálogo (
          {summary.usage.unpriced_deployments.join(', ')}); no suman al coste estimado hasta dar de alta su precio.
        </Alert>
      )}

      {loading && !summary ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress color="primary" />
        </Box>
      ) : summary ? (
        <Box sx={pageContentAreaSx}>
          {/* KPIs con tendencia */}
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 190px), 1fr))',
              gap: 1.5,
              '& > *': { animation: 'cwp-fade-up 300ms cubic-bezier(0.16,1,0.3,1) both' },
              '& > *:nth-of-type(2)': { animationDelay: '40ms' },
              '& > *:nth-of-type(3)': { animationDelay: '80ms' },
              '& > *:nth-of-type(4)': { animationDelay: '120ms' },
              '& > *:nth-of-type(5)': { animationDelay: '160ms' },
            }}
          >
            <KpiCard
              label={`Coste estimado · ${currency}`}
              value={<AnimatedMoney value={usage.estimated_cost} currency={currency} />}
              hint={`${formatInt(usage.llm_calls)} llamadas · tarifa pública`}
              spark={dailyCost}
            />
            <KpiCard
              label="Llamadas LLM"
              value={<AnimatedInt value={usage.llm_calls} />}
              hint={`${formatInt(usage.prompt_tokens)} in · ${formatInt(usage.completion_tokens)} out`}
              spark={dailyCalls}
            />
            <KpiCard
              label="Latencia media"
              value={usage.avg_latency_ms != null ? <><AnimatedInt value={Math.round(usage.avg_latency_ms)} /> ms</> : '—'}
              hint={periodLabel(summary)}
            />
            <KpiCard
              label="Ciclos abiertos"
              value={<AnimatedInt value={ops.cycles_open} />}
              hint={`${ops.cycles_completed} cerrados · ${ops.chat_sessions} chats`}
            />
            <KpiCard
              label="Aprobaciones"
              value={<AnimatedInt value={ops.approvals_pending} />}
              hint={failures ? `${failures} ciclos fallidos/escalados` : `${ops.approvals_rejected} rechazadas`}
              intent={ops.approvals_pending > 0 ? 'warn' : failures ? 'error' : undefined}
            />
          </Box>

          {/* Actividad diaria + salud operativa */}
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1.6fr) minmax(0, 1fr)' },
              gap: 1.5,
            }}
          >
            <Panel
              title={metric === 'calls' ? 'Actividad diaria · llamadas LLM' : 'Actividad diaria · coste estimado'}
              action={
                <Stack direction="row" spacing={0.5}>
                  {(['calls', 'cost'] as const).map((m) => (
                    <CorporateButton
                      key={m}
                      size="small"
                      colorVariant="filterPreset"
                      filterPresetActive={metric === m}
                      onClick={() => setMetric(m)}
                    >
                      {m === 'calls' ? 'Llamadas' : 'Coste'}
                    </CorporateButton>
                  ))}
                </Stack>
              }
            >
              {daily.length === 0 ? (
                <EmptyState
                  icon={<AssessmentOutlinedIcon />}
                  title="Sin actividad en la ventana"
                  description="Cuando los agentes ejecuten ciclos o chats verás aquí la serie diaria."
                />
              ) : (
                <AreaChart
                  key={metric}
                  labels={daily.map((p) => p.date)}
                  series={[
                    metric === 'calls'
                      ? { label: 'Llamadas', color: colors.primary.main, values: dailyCalls }
                      : { label: 'Coste', color: colors.accent.main, values: dailyCost },
                  ]}
                  height={230}
                  formatY={metric === 'calls' ? (v) => formatInt(v) : (v) => formatMoney(v, currency)}
                  formatX={shortDate}
                />
              )}
            </Panel>

            <Panel title="Salud operativa · ciclos por estado">
              <Donut
                segments={[
                  { label: 'Abiertos', value: ops.cycles_open, color: colors.info.main },
                  { label: 'Completados', value: ops.cycles_completed, color: colors.success.main },
                  { label: 'Fallidos', value: ops.cycles_failed, color: colors.error.main },
                  { label: 'Escalados', value: ops.cycles_escalated, color: colors.warning.main },
                  { label: 'Abortados', value: ops.cycles_aborted, color: colors.text.disabled },
                ].filter((s) => s.value > 0)}
                center={
                  <>
                    <Typography sx={{ fontSize: typeScale.title, fontWeight: 500, lineHeight: 1 }}>
                      <AnimatedInt value={ops.cycles_open + ops.cycles_completed + ops.cycles_failed + ops.cycles_escalated + ops.cycles_aborted} />
                    </Typography>
                    <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '9px', letterSpacing: '0.1em', color: 'text.secondary', textTransform: 'uppercase' }}>
                      ciclos
                    </Typography>
                  </>
                }
              />
            </Panel>
          </Box>

          {/* Ranking de agentes + modelo */}
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(0, 1fr)' },
              gap: 1.5,
            }}
          >
            <Panel title="Coste por agente · top 8">
              {byAgent.length === 0 ? (
                <EmptyState
                  icon={<AssessmentOutlinedIcon />}
                  title="Sin consumo en este periodo"
                  description="Cuando los agentes ejecuten ciclos o chat, aquí verás el gasto por agente."
                />
              ) : (
                <BarList
                  items={[...byAgent]
                    .sort((a, b) => b.estimated_cost - a.estimated_cost)
                    .map((row) => ({
                      label: row.agent_name,
                      value: row.estimated_cost,
                      hint: `${formatInt(row.llm_calls)} llamadas · cierre ${formatPct(row.completion_rate)} · ${row.cycles_completed} ok / ${row.cycles_failed + row.cycles_escalated} ko`,
                    }))}
                  formatValue={(v) => formatMoney(v, currency)}
                />
              )}
            </Panel>

            <Panel title="Coste por modelo · top 8">
              {byModel.length === 0 ? (
                <EmptyState
                  icon={<AssessmentOutlinedIcon />}
                  title="Sin desglose por modelo"
                  description="Las llamadas se agrupan por el modelo usado en cada evento."
                />
              ) : (
                <BarList
                  items={[...byModel]
                    .sort((a, b) => b.estimated_cost - a.estimated_cost)
                    .map((row) => ({
                      label: row.deployment,
                      value: row.estimated_cost,
                      hint: `${formatInt(row.llm_calls)} llamadas · ${formatInt(row.prompt_tokens)} in / ${formatInt(row.completion_tokens)} out`,
                    }))}
                  formatValue={(v) => formatMoney(v, currency)}
                />
              )}
            </Panel>
          </Box>

          {/* Tablas detalladas, colapsables */}
          <Panel title="Detalle por agente" collapsible defaultOpen={false}>
            {byAgent.length === 0 ? (
              <EmptyState icon={<AssessmentOutlinedIcon />} title="Sin datos" description="Sin consumo en la ventana seleccionada." />
            ) : (
              <CorporateTable
                density="small"
                columns={[
                  { id: 'agente', label: 'Agente' },
                  { id: 'coste', label: 'Coste' },
                  { id: 'llamadas', label: 'Llamadas' },
                  { id: 'tokens', label: 'Tokens in / out' },
                  { id: 'cierre', label: 'Cierre' },
                  { id: 'por_ciclo', label: 'Coste / ciclo' },
                ]}
              >
                {byAgent.map((row) => (
                  <TableRow key={row.agent_id ?? row.agent_name} hover>
                    <TableCell>
                      <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{row.agent_name}</Typography>
                    </TableCell>
                    <TableCell>{formatMoney(row.estimated_cost, currency)}</TableCell>
                    <TableCell>{formatInt(row.llm_calls)}</TableCell>
                    <TableCell>
                      {formatInt(row.prompt_tokens)} / {formatInt(row.completion_tokens)}
                    </TableCell>
                    <TableCell>
                      {formatPct(row.completion_rate)}
                      <Typography variant="caption" color="text.secondary" display="block">
                        {row.cycles_completed} ok · {row.cycles_failed + row.cycles_escalated} ko
                      </Typography>
                    </TableCell>
                    <TableCell>
                      {row.cost_per_completed != null
                        ? formatMoney(row.cost_per_completed, currency)
                        : '—'}
                    </TableCell>
                  </TableRow>
                ))}
              </CorporateTable>
            )}
          </Panel>

          <Panel title="Inventario de plataforma" collapsible defaultOpen={false}>
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))',
                gap: 1.5,
              }}
            >
              <KpiCard label="Agentes gobernados" value={summary.agents_total} hint={`${summary.agents_enabled} activos`} />
              <KpiCard label="Herramientas" value={summary.mcp_servers} hint={`${summary.mcp_tools} tools`} />
              <KpiCard label="Capacidades" value={summary.skills} hint="publicadas" />
              <KpiCard label="Conocimiento" value={summary.knowledge_areas} hint="áreas segmentadas" />
            </Box>
          </Panel>
        </Box>
      ) : null}
    </PageShell>
  );
}
