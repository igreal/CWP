import { useCallback, useEffect, useState } from 'react';
import AssessmentOutlinedIcon from '@mui/icons-material/AssessmentOutlined';
import {
  Alert,
  Box,
  CircularProgress,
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
  KpiStrip,
  PageContentSection,
  PageHeader,
  PageShell,
  PageToolbar,
  RefreshButton,
} from '../components/ui';
import { colors, typeScale } from '../theme/designTokens';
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

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [periodKey, setPeriodKey] = useState('7d');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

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
  const maxDailyCost = Math.max(0, ...daily.map((point) => point.estimated_cost));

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
          <KpiStrip
            layout="grid"
            md="auto"
            items={[
              {
                value: formatMoney(usage.estimated_cost, currency),
                label: `Coste estimado (${currency})`,
                extras: [`${formatInt(usage.llm_calls)} llamadas`, 'tarifa pública, sin impuestos'],
              },
              {
                value: formatInt(usage.prompt_tokens),
                label: 'Tokens de entrada',
                extras: usage.cached_tokens
                  ? [`${formatInt(usage.cached_tokens)} en caché`]
                  : ['input'],
              },
              {
                value: formatInt(usage.completion_tokens),
                label: 'Tokens de salida',
                extras: ['completion'],
              },
              {
                value: usage.avg_latency_ms != null
                  ? `${formatInt(Math.round(usage.avg_latency_ms))} ms`
                  : '—',
                label: 'Latencia media LLM',
                extras: [periodLabel(summary)],
              },
            ]}
          />

          <KpiStrip
            layout="grid"
            md="auto"
            items={[
              {
                value: ops.cycles_open,
                label: 'Ciclos abiertos',
                extras: [`${ops.chat_sessions} chats`],
              },
              {
                value: ops.cycles_completed,
                label: 'Ciclos cerrados',
                extras: [`${ops.cycles_aborted} abortados`],
              },
              {
                value: ops.cycles_failed + ops.cycles_escalated,
                label: 'Fallos y escalados',
                extras: [`${ops.cycles_failed} fallos`],
                intent: ops.cycles_failed + ops.cycles_escalated > 0 ? 'warning' : undefined,
              },
              {
                value: ops.approvals_pending,
                label: 'Aprobaciones pendientes',
                extras: [`${ops.approvals_rejected} rechazadas`],
              },
            ]}
          />

          <PageContentSection
            title="Coste por agente"
            subtitle="Gasto estimado y tasa de cierre en la ventana seleccionada. Se excluyen ciclos en modo prueba."
          >
            {byAgent.length === 0 ? (
              <EmptyState
                icon={<AssessmentOutlinedIcon />}
                title="Sin consumo en este periodo"
                description="Cuando los agentes ejecuten ciclos o chat, aquí verás tokens y coste por agente."
              />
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
          </PageContentSection>

          <PageContentSection
            title="Coste por modelo"
            subtitle="Modelo usado en cada llamada, con la tarifa vigente en el momento del evento (0 en modelos locales)."
          >
            {byModel.length === 0 ? (
              <EmptyState
                icon={<AssessmentOutlinedIcon />}
                title="Sin desglose por modelo"
                description="Las llamadas se agrupan por el modelo usado en cada evento."
              />
            ) : (
              <CorporateTable
                density="small"
                columns={[
                  { id: 'modelo', label: 'Deployment' },
                  { id: 'coste', label: 'Coste' },
                  { id: 'llamadas', label: 'Llamadas' },
                  { id: 'tokens', label: 'Tokens in / out' },
                ]}
              >
                {byModel.map((row) => (
                  <TableRow key={row.deployment} hover>
                    <TableCell>
                      <Typography sx={{ fontWeight: 600, fontSize: typeScale.body, fontFamily: 'monospace' }}>
                        {row.deployment}
                      </Typography>
                    </TableCell>
                    <TableCell>{formatMoney(row.estimated_cost, currency)}</TableCell>
                    <TableCell>{formatInt(row.llm_calls)}</TableCell>
                    <TableCell>
                      {formatInt(row.prompt_tokens)} / {formatInt(row.completion_tokens)}
                    </TableCell>
                  </TableRow>
                ))}
              </CorporateTable>
            )}
          </PageContentSection>

          {daily.length > 0 && (
            <PageContentSection title="Tendencia de gasto" subtitle="Coste estimado por día en la ventana.">
              <Stack direction="row" spacing={1} alignItems="flex-end" sx={{ minHeight: 96, px: 0.5 }}>
                {daily.map((point) => {
                  const ratio = maxDailyCost > 0 ? point.estimated_cost / maxDailyCost : 0;
                  return (
                    <Box key={point.date} sx={{ flex: 1, minWidth: 0, textAlign: 'center' }}>
                      <Box
                        sx={{
                          height: 72,
                          display: 'flex',
                          alignItems: 'flex-end',
                          justifyContent: 'center',
                        }}
                      >
                        <Box
                          sx={{
                            width: '70%',
                            maxWidth: 28,
                            height: `${Math.max(6, Math.round(ratio * 100))}%`,
                            bgcolor: colors.primary.main,
                            borderRadius: '4px 4px 0 0',
                          }}
                        />
                      </Box>
                      <Typography variant="caption" color="text.secondary" display="block" noWrap>
                        {point.date.slice(5)}
                      </Typography>
                    </Box>
                  );
                })}
              </Stack>
            </PageContentSection>
          )}

          <KpiStrip
            layout="grid"
            md="auto"
            items={[
              { value: summary.agents_total, label: 'Agentes gobernados', extras: [`${summary.agents_enabled} activos`] },
              { value: summary.mcp_servers, label: 'Herramientas', extras: [`${summary.mcp_tools} tools`] },
              { value: summary.skills, label: 'Capacidades', extras: ['publicadas'] },
              { value: summary.knowledge_areas, label: 'Conocimiento General', extras: ['áreas segmentadas'] },
            ]}
          />
        </Box>
      ) : null}
    </PageShell>
  );
}
