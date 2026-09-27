/**
 * Piezas visuales comunes de Organigrama y Procesos (línea Instrumento):
 * medidor de autonomía en puntos, etiquetas DARA, barra de avance segmentada,
 * etiquetas mono y lista de alertas CWM.
 */
import React from 'react';
import { Box, Stack, TextField, TextFieldProps, Tooltip, Typography, SxProps, Theme } from '@mui/material';
import { colors, typography } from '../../theme/designTokens';
import type { Dara, GapMetrics, OrgAlert } from '../../types/org';

export const LEVEL_LABELS = ['Manual', 'Asistido', 'Sombra', 'HITL', 'HOTL', 'HOOTL'];
export const LEVEL_HINTS = [
  'Lo hace una persona sin IA',
  'La persona trabaja con un copiloto',
  'El agente lo hace en paralelo; aún no cuenta',
  'El agente ejecuta; una persona aprueba cada caso',
  'El agente ejecuta; una persona supervisa y puede parar',
  'Autónomo, con auditoría posterior',
];

export const DARA_LABELS: Record<Dara, string> = {
  delegar: 'Delegar',
  automatizar: 'Automatizar',
  redisenar: 'Rediseñar',
  abandonar: 'Abandonar',
  mantener: 'Mantener',
};

export const DARA_HINTS: Record<Dara, string> = {
  delegar: 'Lo asume un digital worker',
  automatizar: 'Regla o herramienta, sin juicio',
  redisenar: 'Cambiar el trabajo antes de automatizarlo',
  abandonar: 'Dejar de hacerlo',
  mantener: 'Se queda en la persona',
};

export const DARA_ORDER: Dara[] = ['delegar', 'automatizar', 'redisenar', 'abandonar', 'mantener'];

export const monoLabelSx: SxProps<Theme> = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.08em',
  textTransform: 'uppercase',
  color: colors.text.secondary,
  lineHeight: 1.4,
};

export function MonoLabel({ children, sx }: { children: React.ReactNode; sx?: SxProps<Theme> }) {
  return (
    <Typography component="span" sx={{ ...(monoLabelSx as object), ...(sx as object) }}>
      {children}
    </Typography>
  );
}

/** Cinco puntos (niveles 1-5): llenos = actual, anillo = hasta el objetivo. */
export function LevelMeter({
  current,
  target,
  size = 7,
  showLabel = false,
}: {
  current: number;
  target: number;
  size?: number;
  showLabel?: boolean;
}) {
  const dots = [1, 2, 3, 4, 5];
  const tip = `Actual: ${LEVEL_LABELS[current] ?? current} · Objetivo: ${LEVEL_LABELS[target] ?? target}`;
  return (
    <Tooltip title={tip} arrow>
      <Stack direction="row" alignItems="center" spacing={1} sx={{ display: 'inline-flex' }}>
        <Box sx={{ display: 'inline-flex', gap: `${Math.max(2, size / 2)}px` }} aria-label={tip}>
          {dots.map((d) => {
            const filled = d <= current;
            const ring = !filled && d <= target;
            return (
              <Box
                key={d}
                sx={{
                  width: size,
                  height: size,
                  borderRadius: '50%',
                  bgcolor: filled ? colors.text.primary : 'transparent',
                  border: `${ring ? 1.5 : 1}px solid ${filled || ring ? colors.text.primary : colors.border.strong}`,
                  opacity: filled ? 1 : ring ? 0.75 : 0.5,
                }}
              />
            );
          })}
        </Box>
        {showLabel && (
          <MonoLabel sx={{ color: colors.text.primary }}>
            {LEVEL_LABELS[current]}
            {target !== current ? ` → ${LEVEL_LABELS[target]}` : ''}
          </MonoLabel>
        )}
      </Stack>
    </Tooltip>
  );
}

export function DaraTag({ dara }: { dara: Dara | null | undefined }) {
  if (!dara) {
    return (
      <Tooltip title="Sin decisión DARA: falta clasificar" arrow>
        <Box component="span" sx={{ ...tagSx, color: colors.warning.main, borderColor: colors.warning.dark }}>
          Sin clasificar
        </Box>
      </Tooltip>
    );
  }
  const style: Record<Dara, SxProps<Theme>> = {
    delegar: { color: colors.text.primary, borderColor: colors.text.secondary },
    automatizar: { color: colors.text.primary, borderColor: colors.border.strong },
    redisenar: { color: colors.warning.main, borderColor: colors.warning.dark },
    abandonar: { color: colors.text.disabled, borderColor: colors.border.strong, textDecoration: 'line-through' },
    mantener: { color: colors.text.secondary, borderColor: colors.border.strong },
  };
  return (
    <Tooltip title={DARA_HINTS[dara]} arrow>
      <Box component="span" sx={{ ...tagSx, ...(style[dara] as object) }}>
        {DARA_LABELS[dara]}
      </Box>
    </Tooltip>
  );
}

const tagSx = {
  display: 'inline-block',
  fontFamily: typography.fontFamilyMono,
  fontSize: '10px',
  letterSpacing: '0.08em',
  textTransform: 'uppercase' as const,
  border: '1px solid',
  borderRadius: '999px',
  px: '8px',
  py: '1px',
  whiteSpace: 'nowrap' as const,
  lineHeight: 1.6,
};

export function Tag({
  children,
  tone = 'neutral',
  sx,
}: {
  children: React.ReactNode;
  tone?: 'neutral' | 'strong' | 'alert' | 'warning' | 'ok';
  sx?: SxProps<Theme>;
}) {
  const tones = {
    neutral: { color: colors.text.secondary, borderColor: colors.border.strong },
    strong: { color: colors.text.primary, borderColor: colors.text.secondary },
    alert: { color: colors.accent.light, borderColor: colors.accent.main },
    warning: { color: colors.warning.main, borderColor: colors.warning.dark },
    ok: { color: colors.success.main, borderColor: colors.success.dark },
  };
  return <Box component="span" sx={{ ...tagSx, ...tones[tone], ...(sx as object) }}>{children}</Box>;
}

/** Barra segmentada 0-100 %. */
export function SegmentBar({ value, segments = 20, height = 6 }: { value: number | null; segments?: number; height?: number }) {
  const pct = value ?? 0;
  const on = Math.round((pct / 100) * segments);
  return (
    <Box sx={{ display: 'flex', gap: '2px', width: '100%' }} aria-label={`${pct} %`}>
      {Array.from({ length: segments }, (_, i) => (
        <Box
          key={i}
          sx={{
            flex: 1,
            height,
            borderRadius: '1px',
            bgcolor: i < on ? colors.text.primary : colors.border.strong,
            opacity: i < on ? 1 : 0.55,
          }}
        />
      ))}
    </Box>
  );
}

export function AgentDot({ name, relation, dim = false }: { name: string; relation?: string; dim?: boolean }) {
  return (
    <Tooltip title={relation === 'usa' ? 'Lo usa' : relation === 'responsable' ? 'Responsable' : ''} arrow disableHoverListener={!relation}>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ minWidth: 0 }}>
        <Box
          sx={{
            width: 6,
            height: 6,
            flexShrink: 0,
            borderRadius: '50%',
            bgcolor: relation === 'usa' ? 'transparent' : colors.text.primary,
            border: `1px solid ${colors.text.primary}`,
            opacity: dim ? 0.6 : 1,
          }}
        />
        <Typography
          noWrap
          sx={{ fontFamily: typography.fontFamilyMono, fontSize: '11px', color: dim ? colors.text.secondary : colors.text.primary }}
        >
          {name}
        </Typography>
      </Stack>
    </Tooltip>
  );
}

export function avanceLabel(m: GapMetrics | undefined | null): string {
  if (!m || m.avance_pct == null) return '—';
  return `${m.avance_pct} %`;
}

const ALERT_ORDER: Record<OrgAlert['level'], number> = { error: 0, warning: 1, gap: 2, info: 3 };
const ALERT_LABEL: Record<OrgAlert['level'], string> = {
  error: 'Regla CWM',
  warning: 'Aviso',
  gap: 'Gap IA',
  info: 'Revisar',
};

export function AlertList({
  alerts,
  onSelect,
  empty = 'Sin alertas.',
  max,
}: {
  alerts: OrgAlert[];
  onSelect?: (a: OrgAlert) => void;
  empty?: string;
  max?: number;
}) {
  const sorted = [...alerts].sort((a, b) => ALERT_ORDER[a.level] - ALERT_ORDER[b.level]);
  const shown = max ? sorted.slice(0, max) : sorted;
  if (!alerts.length) {
    return <Typography variant="body2" color="text.secondary">{empty}</Typography>;
  }
  return (
    <Stack divider={<Box sx={{ borderTop: `1px solid ${colors.border.subtle}` }} />}>
      {shown.map((a, i) => (
        <Box
          key={`${a.rule}-${a.ref.id}-${i}`}
          onClick={onSelect ? () => onSelect(a) : undefined}
          sx={{
            display: 'grid',
            gridTemplateColumns: '12px 96px 1fr',
            gap: 3,
            py: 2.5,
            alignItems: 'baseline',
            cursor: onSelect ? 'pointer' : 'default',
            '&:hover': onSelect ? { bgcolor: colors.background.secondary } : undefined,
          }}
        >
          <Box
            sx={{
              width: 6,
              height: 6,
              borderRadius: '50%',
              mt: '5px',
              bgcolor:
                a.level === 'error'
                  ? colors.accent.main
                  : a.level === 'warning'
                    ? colors.warning.main
                    : a.level === 'gap'
                      ? colors.text.primary
                      : 'transparent',
              border: a.level === 'info' ? `1px solid ${colors.text.secondary}` : 'none',
            }}
          />
          <MonoLabel>{ALERT_LABEL[a.level]}</MonoLabel>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="body2" sx={{ color: colors.text.primary }}>
              {a.title}
            </Typography>
            {a.detail ? (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                {a.detail}
              </Typography>
            ) : null}
          </Box>
        </Box>
      ))}
      {max && sorted.length > max ? (
        <Typography variant="caption" color="text.secondary" sx={{ py: 2 }}>
          y {sorted.length - max} más
        </Typography>
      ) : null}
    </Stack>
  );
}

/** Distribución DARA en una barra apilada monocroma con leyenda. */
export function DaraBar({ porDara }: { porDara: Record<Dara, number> }) {
  const total = DARA_ORDER.reduce((acc, k) => acc + (porDara[k] ?? 0), 0);
  if (!total) return <Typography variant="caption" color="text.secondary">Sin clasificar</Typography>;
  const fills: Record<Dara, string> = {
    delegar: colors.text.primary,
    automatizar: colors.text.secondary,
    redisenar: colors.warning.main,
    abandonar: colors.border.strong,
    mantener: colors.text.disabled,
  };
  return (
    <Box>
      <Box sx={{ display: 'flex', height: 8, borderRadius: '2px', overflow: 'hidden', gap: '2px' }}>
        {DARA_ORDER.filter((k) => porDara[k]).map((k) => (
          <Tooltip key={k} title={`${DARA_LABELS[k]}: ${porDara[k]}`} arrow>
            <Box sx={{ flex: porDara[k], bgcolor: fills[k] }} />
          </Tooltip>
        ))}
      </Box>
      <Stack direction="row" spacing={3} sx={{ mt: 1.5, flexWrap: 'wrap', rowGap: 1 }}>
        {DARA_ORDER.map((k) => (
          <Stack key={k} direction="row" spacing={1} alignItems="center">
            <Box sx={{ width: 8, height: 8, borderRadius: '1px', bgcolor: fills[k] }} />
            <MonoLabel>
              {DARA_LABELS[k]} {porDara[k] ?? 0}
            </MonoLabel>
          </Stack>
        ))}
      </Stack>
    </Box>
  );
}

/** Items de KpiStrip a partir de métricas de gap. */
export function gapKpiItems(m: GapMetrics) {
  return [
    {
      value: m.avance_pct == null ? '—' : m.avance_pct,
      unit: m.avance_pct == null ? undefined : '%',
      label: 'Avance hacia el objetivo IA',
    },
    {
      value: `${m.con_ia_actual}/${m.con_ia_objetivo}`,
      label: 'Con agente hoy / en objetivo',
    },
    { value: m.con_gap, label: 'Unidades de trabajo con gap' },
    {
      value: m.dw_por_construir,
      label: 'Digital workers por construir',
      valueColor: m.dw_por_construir ? colors.accent.light : undefined,
    },
    { value: m.a_abandonar, label: 'Trabajo a abandonar' },
  ];
}

/**
 * TextField de los editores de organización: etiqueta siempre arriba y selects que
 * muestran la opción vacía («— Ninguno —») en lugar de un campo en blanco.
 */
export function OrgField(props: TextFieldProps) {
  const { InputLabelProps, SelectProps, ...rest } = props;
  return (
    <TextField
      size="small"
      {...rest}
      InputLabelProps={rest.label ? { shrink: true, ...InputLabelProps } : InputLabelProps}
      SelectProps={props.select ? { displayEmpty: true, ...SelectProps } : SelectProps}
    />
  );
}
