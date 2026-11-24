import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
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
  Kbd,
  RefreshButton,
  StatusDotChip,
  type StatusDotIntent,
} from '../components/ui';
import { BarList, Sparkline, ThinBarChart } from '../components/charts/Charts';
import { useCountUp } from '../hooks/useCountUp';
import { bandejaApi, noticeHref, sinceLabel, type Notice } from '../services/busApi';
import { colors, fx, typeScale, typography } from '../theme/designTokens';
import { cardSurfaceSx, pageContentAreaSx } from '../theme/surfaceStyles';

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

const monoLabelSx = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '10.5px',
  letterSpacing: '0.1em',
  textTransform: 'uppercase',
  color: 'text.secondary',
  fontWeight: 600,
} as const;

/** Tarjeta soft (blanca, radio grande, sombra suave en claro) con cabecera mono y cuerpo colapsable. */
function Panel({
  title,
  action,
  collapsible = false,
  defaultOpen = true,
  flush = false,
  children,
}: {
  title: React.ReactNode;
  action?: React.ReactNode;
  collapsible?: boolean;
  defaultOpen?: boolean;
  flush?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Box
      sx={{
        ...cardSurfaceSx(),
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
          px: 2.5,
          pt: 2,
          pb: 1.25,
          display: 'flex',
          alignItems: 'center',
          gap: 1,
          minHeight: 48,
          cursor: collapsible ? 'pointer' : 'default',
          userSelect: 'none',
        }}
      >
        <Typography sx={monoLabelSx}>{title}</Typography>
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
        <Box sx={flush ? { pb: 1 } : { px: 2.5, pb: 2.5 }}>{children}</Box>
      </Collapse>
    </Box>
  );
}

/** Segmentado pill (filtros del panel): activo = tinta, resto = texto secundario. */
function Segmented<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: { key: T; label: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <Box
      role="tablist"
      sx={{ display: 'inline-flex', p: '3px', gap: '2px', borderRadius: 999, bgcolor: colors.background.secondary, border: `1px solid ${colors.border.subtle}` }}
    >
      {options.map((o) => {
        const active = o.key === value;
        return (
          <Box
            key={o.key}
            component="button"
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(o.key)}
            sx={{
              all: 'unset',
              cursor: 'pointer',
              px: 1.25,
              height: 24,
              display: 'inline-flex',
              alignItems: 'center',
              borderRadius: 999,
              fontFamily: typography.fontFamilyMono,
              fontSize: typeScale.micro,
              letterSpacing: '0.06em',
              textTransform: 'uppercase',
              color: active ? colors.primary.contrastText : colors.text.secondary,
              bgcolor: active ? colors.primary.main : 'transparent',
              transition: `background-color ${fx.duration.fast}ms ease-out, color ${fx.duration.fast}ms ease-out`,
              '&:hover': active ? {} : { color: colors.text.primary },
              '&:focus-visible': { outline: `2px solid ${colors.text.primary}`, outlineOffset: 1 },
            }}
          >
            {o.label}
          </Box>
        );
      })}
    </Box>
  );
}

function KpiCard({
  value,
  label,
  hint,
  spark,
  intent,
  hero = false,
}: {
  value: React.ReactNode;
  label: string;
  hint?: React.ReactNode;
  spark?: number[];
  intent?: 'ok' | 'warn' | 'error';
  /** Cifra principal en la tipografía de matriz de puntos. */
  hero?: boolean;
}) {
  const intentColor = intent === 'error' ? colors.error.main : intent === 'warn' ? colors.warning.main : undefined;
  return (
    <Box
      sx={{
        ...cardSurfaceSx({ interactive: true }),
        px: 2.5,
        py: 2,
        display: 'flex',
        flexDirection: 'column',
        gap: 1,
        minWidth: 0,
      }}
    >
      <Typography sx={{ ...monoLabelSx, fontSize: '10px' }}>{label}</Typography>
      <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: 1.5, minWidth: 0 }}>
        <Typography
          sx={{
            fontFamily: hero ? typography.fontFamilyHighlight : undefined,
            fontSize: hero ? '40px' : typeScale.title,
            lineHeight: 1,
            fontWeight: hero ? 700 : 500,
            letterSpacing: hero ? '-0.01em' : undefined,
            color: intentColor ?? colors.text.primary,
            fontVariantNumeric: 'tabular-nums',
            whiteSpace: 'nowrap',
          }}
        >
          {value}
        </Typography>
        {spark && spark.length > 1 && (
          <Box sx={{ ml: 'auto', flexShrink: 0, opacity: 0.9 }}>
            <Sparkline data={spark} width={84} height={26} color={intentColor ?? colors.text.secondary} />
          </Box>
        )}
      </Box>
      {hint && (
        <Typography component="div" sx={{ fontSize: typeScale.micro, color: 'text.secondary' }} noWrap>
          {hint}
        </Typography>
      )}
    </Box>
  );
}

/** Mini matriz de resultados de ciclo por fila: un punto por ciclo (tinta = ok, rojo = ko). */
function OutcomeDots({ ok, ko, max = 24 }: { ok: number; ko: number; max?: number }) {
  const total = ok + ko;
  if (total === 0) {
    return <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: 'text.disabled' }}>—</Typography>;
  }
  const scale = total > max ? max / total : 1;
  const nKo = ko > 0 ? Math.max(1, Math.round(ko * scale)) : 0;
  const nOk = Math.min(max - nKo, Math.round(ok * scale));
  return (
    <Box sx={{ display: 'flex', gap: '3px', alignItems: 'center' }} title={`${ok} ok · ${ko} ko`} aria-label={`${ok} ciclos ok, ${ko} con fallo`}>
      {Array.from({ length: nOk + nKo }, (_, i) => (
        <Box key={i} sx={{ width: 5, height: 5, borderRadius: '50%', bgcolor: i < nOk ? colors.chartPalette[1] : colors.error.main }} />
      ))}
    </Box>
  );
}

/** Pill de acción con atajo visible. */
function ShortcutButton({
  children,
  kbd,
  variant = 'primary',
  onClick,
}: {
  children: React.ReactNode;
  kbd: string;
  variant?: 'primary' | 'ghost';
  onClick: () => void;
}) {
  const primary = variant === 'primary';
  return (
    <Box
      component="button"
      type="button"
      onClick={onClick}
      sx={{
        all: 'unset',
        cursor: 'pointer',
        display: 'inline-flex',
        alignItems: 'center',
        height: 30,
        pl: 1.5,
        pr: 0.75,
        borderRadius: 999,
        fontSize: typeScale.caption,
        fontWeight: 600,
        whiteSpace: 'nowrap',
        color: primary ? colors.primary.contrastText : colors.text.primary,
        bgcolor: primary ? colors.primary.main : 'transparent',
        border: `1px solid ${primary ? colors.primary.main : colors.border.strong}`,
        transition: `background-color ${fx.duration.fast}ms ease-out, border-color ${fx.duration.fast}ms ease-out`,
        '&:hover': primary ? { bgcolor: colors.primary.dark } : { borderColor: colors.text.secondary },
        '&:focus-visible': { outline: `2px solid ${colors.text.primary}`, outlineOffset: 2 },
      }}
    >
      {children}
      <Kbd onDark={primary}>{kbd}</Kbd>
    </Box>
  );
}

const SEVERITY_INTENT: Record<Notice['severidad'], StatusDotIntent> = {
  info: 'info',
  warning: 'warning',
  error: 'error',
  success: 'success',
};

/** «Te espera»: avisos sin leer de la bandeja; ⏎ abre el seleccionado, Esc lo descarta. */
function NeedsYouPanel() {
  const navigate = useNavigate();
  const [items, setItems] = useState<Notice[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    bandejaApi
      .list('sin_leer')
      .then((r) => {
        const sorted = [...(r.avisos ?? [])].sort((a, b) => Number(b.requiere_respuesta) - Number(a.requiere_respuesta));
        setItems(sorted.slice(0, 6));
        setFailed(false);
      })
      .catch(() => {
        setItems([]);
        setFailed(true);
      });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const open = useCallback(
    (n: Notice) => {
      void bandejaApi.mark(n.id, { leido: true }).catch(() => undefined);
      navigate(noticeHref(n.enlace) ?? '/app/inbox');
    },
    [navigate],
  );

  const dismiss = useCallback((n: Notice) => {
    setItems((prev) => (prev ?? []).filter((x) => x.id !== n.id));
    void bandejaApi.mark(n.id, { leido: true }).catch(() => undefined);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!items?.length || e.metaKey || e.ctrlKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const typing = !!target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
      if (typing) return;
      const inPanel = !!target && !!rootRef.current?.contains(target);
      const onOtherControl = !!target && !inPanel && /^(BUTTON|A)$/.test(target.tagName);
      if (onOtherControl) return;
      const current = items[Math.min(active, items.length - 1)];
      if (e.key === 'Enter' && !(inPanel && target?.tagName === 'BUTTON')) {
        e.preventDefault();
        open(current);
      } else if (e.key === 'Escape') {
        e.preventDefault();
        dismiss(current);
      } else if (e.key === 'ArrowDown' || e.key === 'j') {
        setActive((i) => Math.min(items.length - 1, i + 1));
      } else if (e.key === 'ArrowUp' || e.key === 'k') {
        setActive((i) => Math.max(0, i - 1));
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [items, active, open, dismiss]);

  const count = items?.length ?? 0;

  return (
    <Panel
      title="Te espera"
      flush
      action={count > 0 ? <StatusDotChip intent="accent" filled pulse label={`${count} pendiente${count === 1 ? '' : 's'}`} /> : undefined}
    >
      <Box ref={rootRef}>
        {items === null ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress size={20} />
          </Box>
        ) : count === 0 ? (
          <Box sx={{ px: 2.5, py: 3 }}>
            <StatusDotChip intent={failed ? 'warning' : 'success'} label={failed ? 'Bandeja no disponible' : 'Todo al día'} />
            <Typography sx={{ mt: 1.25, fontSize: typeScale.caption, color: 'text.secondary' }}>
              {failed ? 'No se pudo leer la bandeja ahora mismo.' : 'Ningún agente necesita tu respuesta.'}
            </Typography>
          </Box>
        ) : (
          items.map((n, i) => {
            const selected = i === Math.min(active, count - 1);
            return (
              <Box
                key={n.id}
                onMouseEnter={() => setActive(i)}
                sx={{
                  mx: 1,
                  px: 1.5,
                  py: 1.25,
                  borderRadius: '14px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 0.75,
                  bgcolor: selected ? colors.background.secondary : 'transparent',
                  transition: `background-color ${fx.duration.fast}ms ease-out`,
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, minWidth: 0 }}>
                  <StatusDotChip
                    intent={n.requiere_respuesta ? 'accent' : SEVERITY_INTENT[n.severidad]}
                    filled={n.requiere_respuesta}
                    label={n.requiere_respuesta ? 'Respuesta' : n.tipo}
                  />
                  <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, minWidth: 0 }} noWrap title={n.titulo}>
                    {n.titulo}
                  </Typography>
                  <Typography sx={{ ml: 'auto', flexShrink: 0, fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: 'text.disabled' }}>
                    {sinceLabel(n.creado)}
                  </Typography>
                </Box>
                {(n.agente?.nombre || n.cuerpo) && (
                  <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }} noWrap>
                    {[n.agente?.nombre, n.cuerpo].filter(Boolean).join(' · ')}
                  </Typography>
                )}
                {selected && (
                  <Stack direction="row" spacing={1} sx={{ pt: 0.25, animation: 'cwp-fade-in 140ms ease-out both' }}>
                    <ShortcutButton kbd="⏎" onClick={() => open(n)}>
                      {n.requiere_respuesta ? 'Responder' : 'Abrir'}
                    </ShortcutButton>
                    <ShortcutButton kbd="Esc" variant="ghost" onClick={() => dismiss(n)}>
                      Descartar
                    </ShortcutButton>
                  </Stack>
                )}
              </Box>
            );
          })
        )}
      </Box>
    </Panel>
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

const todayIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [periodKey, setPeriodKey] = useState('7d');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [metric, setMetric] = useState<'calls' | 'cost'>('calls');
  const [chartMode, setChartMode] = useState<'bars' | 'dots'>('bars');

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
  const cyclesTotal = ops.cycles_open + ops.cycles_completed + ops.cycles_failed + ops.cycles_escalated + ops.cycles_aborted;
  const nowIndex = useMemo(() => {
    const i = daily.findIndex((p) => p.date === todayIso());
    return i >= 0 ? i : undefined;
  }, [daily]);
  const agentsByCost = useMemo(() => [...byAgent].sort((a, b) => b.estimated_cost - a.estimated_cost), [byAgent]);

  const health: { label: string; value: number; intent: StatusDotIntent }[] = [
    { label: 'Abiertos', value: ops.cycles_open, intent: 'info' },
    { label: 'Completados', value: ops.cycles_completed, intent: 'success' },
    { label: 'Fallidos', value: ops.cycles_failed, intent: 'error' },
    { label: 'Escalados', value: ops.cycles_escalated, intent: 'warning' },
    { label: 'Abortados', value: ops.cycles_aborted, intent: 'neutral' },
  ];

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
        <Box sx={{ ...pageContentAreaSx, gap: 2 }}>
          {/* KPIs: cifra hero en matriz de puntos + etiqueta mono */}
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))',
              gap: 2,
              '& > *': { animation: 'cwp-fade-up 300ms cubic-bezier(0.16,1,0.3,1) both' },
              '& > *:nth-of-type(2)': { animationDelay: '40ms' },
              '& > *:nth-of-type(3)': { animationDelay: '80ms' },
              '& > *:nth-of-type(4)': { animationDelay: '120ms' },
              '& > *:nth-of-type(5)': { animationDelay: '160ms' },
            }}
          >
            <KpiCard
              hero
              label={`Coste estimado · ${currency}`}
              value={<AnimatedMoney value={usage.estimated_cost} currency={currency} />}
              hint={`${formatInt(usage.llm_calls)} llamadas · tarifa pública`}
              spark={dailyCost}
            />
            <KpiCard
              hero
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
              hint={
                failures ? (
                  <StatusDotChip intent="error" label={`${failures} fallidos/escalados`} sx={{ height: 18 }} />
                ) : (
                  `${ops.approvals_rejected} rechazadas`
                )
              }
              intent={ops.approvals_pending > 0 ? 'warn' : failures ? 'error' : undefined}
            />
          </Box>

          {/* Actividad diaria + te espera */}
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1.7fr) minmax(0, 1fr)' },
              gap: 2,
              alignItems: 'start',
            }}
          >
            <Panel
              title={metric === 'calls' ? 'Actividad diaria · llamadas LLM' : 'Actividad diaria · coste estimado'}
              action={
                <Stack direction="row" spacing={1}>
                  <Segmented
                    value={metric}
                    onChange={setMetric}
                    options={[
                      { key: 'calls', label: 'Llamadas' },
                      { key: 'cost', label: 'Coste' },
                    ]}
                  />
                  <Segmented
                    value={chartMode}
                    onChange={setChartMode}
                    options={[
                      { key: 'bars', label: 'Barras' },
                      { key: 'dots', label: 'Puntos' },
                    ]}
                  />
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
                <>
                  <ThinBarChart
                    key={`${metric}-${chartMode}`}
                    labels={daily.map((p) => p.date)}
                    values={metric === 'calls' ? dailyCalls : dailyCost}
                    nowIndex={nowIndex}
                    nowLabel="Hoy"
                    mode={chartMode}
                    height={220}
                    formatY={metric === 'calls' ? (v) => `${formatInt(v)} llamadas` : (v) => formatMoney(v, currency)}
                    formatX={shortDate}
                    ariaLabel={metric === 'calls' ? 'Llamadas LLM por día' : 'Coste estimado por día'}
                  />
                  <Box sx={{ mt: 2, display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center' }}>
                    <Typography sx={{ ...monoLabelSx, fontSize: '10px', mr: 0.5 }}>
                      Ciclos · {formatInt(cyclesTotal)}
                    </Typography>
                    {health
                      .filter((h) => h.value > 0)
                      .map((h) => (
                        <StatusDotChip key={h.label} intent={h.intent} label={`${h.label} ${formatInt(h.value)}`} />
                      ))}
                  </Box>
                </>
              )}
            </Panel>

            <NeedsYouPanel />
          </Box>

          {/* Flujos por agente: tabla con matriz de resultados por fila */}
          <Panel title={`Flujos por agente · ${byAgent.length}`} flush>
            {byAgent.length === 0 ? (
              <Box sx={{ px: 2.5, pb: 2 }}>
                <EmptyState
                  icon={<AssessmentOutlinedIcon />}
                  title="Sin consumo en este periodo"
                  description="Cuando los agentes ejecuten ciclos o chat, aquí verás su actividad."
                />
              </Box>
            ) : (
              <CorporateTable
                density="small"
                columns={[
                  { id: 'agente', label: 'Agente' },
                  { id: 'estado', label: 'Estado' },
                  { id: 'ciclos', label: 'Ciclos' },
                  { id: 'cierre', label: 'Cierre' },
                  { id: 'llamadas', label: 'Llamadas' },
                  { id: 'coste', label: 'Coste' },
                  { id: 'por_ciclo', label: 'Coste / ciclo' },
                ]}
              >
                {agentsByCost.map((row) => {
                  const ko = row.cycles_failed + row.cycles_escalated;
                  const intent: StatusDotIntent = ko > 0 ? (row.cycles_failed > 0 ? 'error' : 'warning') : row.cycles_completed > 0 ? 'success' : 'neutral';
                  const label = ko > 0 ? (row.cycles_failed > 0 ? 'Con fallos' : 'Escalado') : row.cycles_completed > 0 ? 'Sano' : 'Sin ciclos';
                  return (
                    <TableRow key={row.agent_id ?? row.agent_name} hover>
                      <TableCell>
                        <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{row.agent_name}</Typography>
                      </TableCell>
                      <TableCell>
                        <StatusDotChip intent={intent} label={label} />
                      </TableCell>
                      <TableCell>
                        <OutcomeDots ok={row.cycles_completed} ko={ko} />
                      </TableCell>
                      <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption }}>{formatPct(row.completion_rate)}</TableCell>
                      <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption }}>{formatInt(row.llm_calls)}</TableCell>
                      <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption }}>{formatMoney(row.estimated_cost, currency)}</TableCell>
                      <TableCell sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption }}>
                        {row.cost_per_completed != null ? formatMoney(row.cost_per_completed, currency) : '—'}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </CorporateTable>
            )}
          </Panel>

          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(0, 1fr)' },
              gap: 2,
              alignItems: 'start',
            }}
          >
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

            <Panel title="Inventario de plataforma" collapsible defaultOpen>
              <Box
                sx={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 150px), 1fr))',
                  gap: 1.5,
                }}
              >
                <KpiCard label="Agentes" value={summary.agents_total} hint={`${summary.agents_enabled} activos`} />
                <KpiCard label="Herramientas" value={summary.mcp_servers} hint={`${summary.mcp_tools} tools`} />
                <KpiCard label="Capacidades" value={summary.skills} hint="publicadas" />
                <KpiCard label="Conocimiento" value={summary.knowledge_areas} hint="áreas" />
              </Box>
            </Panel>
          </Box>
        </Box>
      ) : null}
    </PageShell>
  );
}
