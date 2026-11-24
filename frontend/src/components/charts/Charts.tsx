/**
 * Gráficos SVG sin dependencias, estilo instrumento: trazos finos,
 * retícula mínima y animación de «dibujado» al montar.
 *
 * - Sparkline: línea de tendencia mínima para KPIs.
 * - AreaChart: serie temporal con relleno degradado y puntos.
 * - BarList: barras horizontales con etiqueta y valor (rankings).
 * - Donut: distribución por estado con centro libre para cifra.
 * - ThinBarChart: barras finas / matriz de puntos monocromas con cursor «ahora».
 */
import { useMemo, useState } from 'react';
import { Box, Tooltip, Typography } from '@mui/material';
import { colors, typeScale, typography } from '../../theme/designTokens';

/* ── helpers ── */

function niceMax(v: number): number {
  if (v <= 0) return 1;
  const exp = Math.floor(Math.log10(v));
  const base = Math.pow(10, exp);
  const n = v / base;
  const m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  return m * base;
}

function pathFrom(points: { x: number; y: number }[]): string {
  return points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' ');
}

const monoTextAttrs = {
  fontFamily: typography.fontFamilyMono,
  fontSize: typeScale.micro,
  fill: colors.text.disabled,
} as const;

/* ── Sparkline ── */

export function Sparkline({
  data,
  width = 120,
  height = 32,
  color = colors.primary.main,
  fill = true,
}: {
  data: number[];
  width?: number;
  height?: number;
  color?: string;
  fill?: boolean;
}) {
  const pad = 2;
  const max = Math.max(1, ...data);
  const min = Math.min(0, ...data);
  const range = Math.max(1e-9, max - min);
  const pts = data.map((v, i) => ({
    x: pad + (i / Math.max(1, data.length - 1)) * (width - pad * 2),
    y: height - pad - ((v - min) / range) * (height - pad * 2),
  }));
  const line = pathFrom(pts);
  const gid = useMemo(() => `sp-${Math.random().toString(36).slice(2, 8)}`, []);
  if (data.length === 0) return null;
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden style={{ display: 'block' }}>
      {fill && (
        <path
          d={`${line} L${pts[pts.length - 1].x},${height - pad} L${pts[0].x},${height - pad} Z`}
          fill={`url(#${gid})`}
          style={{ animation: 'cwp-chart-fade 900ms ease-out both' }}
        />
      )}
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity={0.22} />
          <stop offset="100%" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path
        d={line}
        fill="none"
        stroke={color}
        strokeWidth={1.5}
        strokeLinejoin="round"
        strokeLinecap="round"
        style={{ ['--cwp-draw-len' as never]: 400, animation: 'cwp-chart-draw 800ms cubic-bezier(0.16,1,0.3,1) both' }}
        strokeDasharray={400}
      />
    </svg>
  );
}

/* ── AreaChart ── */

export interface AreaSeries {
  label: string;
  color: string;
  values: number[];
}

export function AreaChart({
  labels,
  series,
  height = 220,
  formatY = (v: number) => String(Math.round(v)),
  formatX = (l: string) => l,
}: {
  labels: string[];
  series: AreaSeries[];
  height?: number;
  formatY?: (v: number) => string;
  formatX?: (label: string) => string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const width = 720;
  const padL = 44;
  const padR = 8;
  const padT = 10;
  const padB = 22;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const max = niceMax(Math.max(0, ...series.flatMap((s) => s.values)));
  const n = Math.max(2, labels.length);
  const xAt = (i: number) => padL + (i / (n - 1)) * innerW;
  const yAt = (v: number) => padT + innerH - (v / max) * innerH;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);

  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const rect = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
    const rel = ((e.clientX - rect.left) / rect.width) * width;
    const i = Math.round(((rel - padL) / innerW) * (n - 1));
    setHover(Math.max(0, Math.min(n - 1, i)));
  };

  const gid = useMemo(() => `ac-${Math.random().toString(36).slice(2, 8)}`, []);

  return (
    <Box sx={{ position: 'relative' }}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height={height}
        role="img"
        aria-label="Serie temporal"
        style={{ display: 'block' }}
      >
        <defs>
          {series.map((s, si) => (
            <linearGradient key={si} id={`${gid}-${si}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity={0.25} />
              <stop offset="100%" stopColor={s.color} stopOpacity={0.01} />
            </linearGradient>
          ))}
        </defs>

        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={padL} x2={width - padR} y1={yAt(t)} y2={yAt(t)} stroke={colors.border.subtle} strokeWidth={1} />
            <text x={padL - 8} y={yAt(t) + 3} textAnchor="end" {...monoTextAttrs}>
              {formatY(t)}
            </text>
          </g>
        ))}

        {labels.map((l, i) =>
          i % Math.ceil(labels.length / 7) === 0 || i === labels.length - 1 ? (
            <text key={i} x={xAt(i)} y={height - 6} textAnchor="middle" {...monoTextAttrs}>
              {formatX(l)}
            </text>
          ) : null,
        )}

        {series.map((s, si) => {
          const pts = s.values.map((v, i) => ({ x: xAt(i), y: yAt(v) }));
          const line = pathFrom(pts);
          return (
            <g key={si}>
              <path
                d={`${line} L${pts[pts.length - 1].x},${yAt(0)} L${pts[0].x},${yAt(0)} Z`}
                fill={`url(#${gid}-${si})`}
                style={{ animation: 'cwp-chart-fade 900ms ease-out both' }}
              />
              <path
                d={line}
                fill="none"
                stroke={s.color}
                strokeWidth={1.75}
                strokeLinejoin="round"
                strokeLinecap="round"
                strokeDasharray={2400}
                style={{ ['--cwp-draw-len' as never]: 2400, animation: 'cwp-chart-draw 900ms cubic-bezier(0.16,1,0.3,1) both' }}
              />
            </g>
          );
        })}

        {hover !== null && (
          <g>
            <line
              x1={xAt(hover)}
              x2={xAt(hover)}
              y1={padT}
              y2={padT + innerH}
              stroke={colors.border.strong}
              strokeDasharray="3 3"
            />
            {series.map((s, si) => (
              <circle key={si} cx={xAt(hover)} cy={yAt(s.values[hover] ?? 0)} r={3.5} fill={s.color} stroke={colors.background.paper} strokeWidth={1.5} />
            ))}
          </g>
        )}

        <rect
          x={padL}
          y={padT}
          width={innerW}
          height={innerH}
          fill="transparent"
          onMouseMove={onMove}
          onMouseLeave={() => setHover(null)}
        />
      </svg>

      {hover !== null && (
        <Box
          sx={{
            position: 'absolute',
            top: 0,
            left: `calc(${((padL + (hover / (n - 1)) * innerW) / width) * 100}% )`,
            transform: `translateX(${hover > n / 2 ? '-110%' : '10px'})`,
            pointerEvents: 'none',
            bgcolor: colors.background.elevated,
            border: `1px solid ${colors.border.strong}`,
            borderRadius: '8px',
            px: 1.25,
            py: 0.75,
            animation: 'cwp-fade-in 120ms ease-out both',
            whiteSpace: 'nowrap',
          }}
        >
          <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: colors.text.secondary, display: 'block', mb: 0.25 }}>
            {formatX(labels[hover])}
          </Typography>
          {series.map((s, i) => (
            <Typography key={i} sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption, color: s.color, display: 'block' }}>
              ● {s.label}: {formatY(s.values[hover] ?? 0)}
            </Typography>
          ))}
        </Box>
      )}
    </Box>
  );
}

/* ── BarList ── */

export function BarList({
  items,
  formatValue = (v: number) => String(v),
  maxItems = 8,
}: {
  items: { label: string; value: number; hint?: string; color?: string }[];
  formatValue?: (v: number) => string;
  maxItems?: number;
}) {
  const top = items.slice(0, maxItems);
  const max = Math.max(1e-9, ...top.map((i) => i.value));
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
      {top.map((it, i) => (
        <Tooltip key={it.label} title={it.hint ?? it.label} placement="top" disableHoverListener={!it.hint}>
          <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(90px, 180px) 1fr auto', gap: 1.5, alignItems: 'center' }}>
            <Typography
              noWrap
              sx={{ fontSize: typeScale.caption, color: colors.text.primary }}
              title={it.label}
            >
              {it.label}
            </Typography>
            <Box sx={{ height: 8, bgcolor: colors.background.secondary, borderRadius: '2px', overflow: 'hidden' }}>
              <Box
                sx={{
                  height: '100%',
                  width: `${(it.value / max) * 100}%`,
                  bgcolor: it.color ?? colors.chartPalette[i % colors.chartPalette.length],
                  transformOrigin: 'left',
                  animation: `cwp-bar-grow 600ms cubic-bezier(0.16,1,0.3,1) ${i * 60}ms both`,
                  borderRadius: '2px',
                }}
              />
            </Box>
            <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption, color: colors.text.secondary, minWidth: 56, textAlign: 'right' }}>
              {formatValue(it.value)}
            </Typography>
          </Box>
        </Tooltip>
      ))}
    </Box>
  );
}

/* ── Donut ── */

export function Donut({
  segments,
  size = 168,
  thickness = 18,
  center,
}: {
  segments: { label: string; value: number; color: string }[];
  size?: number;
  thickness?: number;
  center?: React.ReactNode;
}) {
  const total = Math.max(1e-9, segments.reduce((a, s) => a + s.value, 0));
  const r = (size - thickness) / 2;
  const c = 2 * Math.PI * r;
  let acc = 0;
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 3, flexWrap: 'wrap' }}>
      <Box sx={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} style={{ transform: 'rotate(-90deg)', display: 'block' }}>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={colors.background.secondary} strokeWidth={thickness} />
          {segments.map((s, i) => {
            const frac = s.value / total;
            const dash = `${(frac * c).toFixed(2)} ${c.toFixed(2)}`;
            const offset = -acc * c;
            acc += frac;
            return (
              <circle
                key={i}
                cx={size / 2}
                cy={size / 2}
                r={r}
                fill="none"
                stroke={s.color}
                strokeWidth={thickness}
                strokeDasharray={dash}
                strokeDashoffset={offset}
                style={{ animation: `cwp-chart-fade 700ms ease-out ${i * 80}ms both` }}
              />
            );
          })}
        </svg>
        {center && (
          <Box
            sx={{
              position: 'absolute',
              inset: 0,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
            }}
          >
            {center}
          </Box>
        )}
      </Box>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, minWidth: 140 }}>
        {segments.map((s, i) => (
          <Box key={i} sx={{ display: 'flex', alignItems: 'center', gap: 1, animation: `cwp-fade-up 300ms ${i * 50}ms both` }}>
            <Box sx={{ width: 8, height: 8, borderRadius: '2px', bgcolor: s.color, flexShrink: 0 }} />
            <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary, flex: 1 }}>{s.label}</Typography>
            <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption, color: colors.text.primary }}>
              {s.value}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}

/* ── ThinBarChart ── */

/**
 * Barras finas monocromas (tinta + opacidades) o matriz de puntos, con cursor vertical
 * «ahora» en lima. Sin degradados: tono plano por columna.
 */
export function ThinBarChart({
  labels,
  values,
  nowIndex,
  nowLabel = 'Ahora',
  mode = 'bars',
  height = 200,
  formatY = (v: number) => String(Math.round(v)),
  formatX = (l: string) => l,
  ariaLabel = 'Serie temporal',
}: {
  labels: string[];
  values: number[];
  /** Columna del cursor «ahora» (p. ej. hoy); las posteriores se dibujan como previstas. */
  nowIndex?: number;
  nowLabel?: string;
  mode?: 'bars' | 'dots';
  height?: number;
  formatY?: (v: number) => string;
  formatX?: (label: string) => string;
  ariaLabel?: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const width = 720;
  const padX = 8;
  const padT = 30;
  const padB = 22;
  const innerW = width - padX * 2;
  const innerH = height - padT - padB;
  const n = Math.max(1, values.length);
  const colW = innerW / n;
  const barW = Math.max(2, Math.min(10, colW * 0.42));
  const max = Math.max(1, ...values);
  const baseY = padT + innerH;
  const xAt = (i: number) => padX + colW * i + colW / 2;
  const ink = colors.chartPalette[0];
  const inkSoft = colors.chartPalette[2];
  const dotPitch = 7;
  const dotR = Math.min(2.4, barW / 2);
  const maxDots = Math.floor(innerH / dotPitch);
  const labelEvery = Math.max(1, Math.ceil(n / 8));
  const hasNow = nowIndex != null && nowIndex >= 0 && nowIndex < n;

  const tone = (i: number) => {
    if (hasNow && i === nowIndex) return colors.accent.main;
    if (hover === i) return ink;
    if (hasNow && i > (nowIndex as number)) return inkSoft;
    return colors.chartPalette[1];
  };

  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const rect = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
    const rel = ((e.clientX - rect.left) / rect.width) * width;
    setHover(Math.max(0, Math.min(n - 1, Math.floor((rel - padX) / colW))));
  };

  const nowX = hasNow ? xAt(nowIndex as number) : 0;
  const nowText = `${nowLabel} · ${formatX(labels[nowIndex ?? 0] ?? '')}`.toUpperCase();
  const nowPillW = nowText.length * 7.6 + 30;
  const nowPillX = Math.min(width - padX - nowPillW, Math.max(padX, nowX - nowPillW / 2));

  return (
    <Box sx={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" height={height} role="img" aria-label={ariaLabel} style={{ display: 'block' }}>
        <line x1={padX} x2={width - padX} y1={baseY + 0.5} y2={baseY + 0.5} stroke={colors.border.strong} strokeWidth={1} />

        {values.map((v, i) => {
          const h = (v / max) * innerH;
          const x = xAt(i);
          if (mode === 'dots') {
            const count = v > 0 ? Math.max(1, Math.round((v / max) * maxDots)) : 0;
            return (
              <g key={i} style={{ animation: `cwp-chart-fade 500ms ease-out ${Math.min(i * 12, 360)}ms both` }}>
                {Array.from({ length: count }, (_, k) => (
                  <circle
                    key={k}
                    cx={x}
                    cy={baseY - dotPitch / 2 - k * dotPitch}
                    r={dotR}
                    fill={tone(i)}
                    stroke={hasNow && i === nowIndex ? ink : undefined}
                    strokeWidth={hasNow && i === nowIndex ? 0.75 : undefined}
                  />
                ))}
              </g>
            );
          }
          return (
            <rect
              key={i}
              x={x - barW / 2}
              y={baseY - h}
              width={barW}
              height={Math.max(v > 0 ? 1.5 : 0, h)}
              rx={Math.min(2, barW / 2)}
              fill={tone(i)}
              stroke={hasNow && i === nowIndex ? ink : undefined}
              strokeWidth={hasNow && i === nowIndex ? 1 : undefined}
              style={{
                transformBox: 'fill-box',
                transformOrigin: 'bottom',
                animation: `cwp-bar-rise 600ms cubic-bezier(0.16,1,0.3,1) ${Math.min(i * 12, 360)}ms both`,
              }}
            />
          );
        })}

        {labels.map((l, i) =>
          (i % labelEvery === 0 && n - 1 - i >= labelEvery / 2) || i === n - 1 ? (
            <text key={i} x={xAt(i)} y={height - 6} textAnchor="middle" {...monoTextAttrs}>
              {formatX(l)}
            </text>
          ) : null,
        )}

        {hasNow && (
          <g aria-hidden>
            <line x1={nowX} x2={nowX} y1={padT - 6} y2={baseY} stroke={ink} strokeWidth={1} strokeDasharray="2 3" />
            <rect x={nowPillX} y={2} width={nowPillW} height={20} rx={10} fill={ink} />
            <circle cx={nowPillX + 11} cy={12} r={3} fill={colors.accent.main} />
            <text x={nowPillX + 20} y={15.5} fontFamily={typography.fontFamilyMono} fontSize={typeScale.micro} fill={colors.primary.contrastText} letterSpacing="0.06em">
              {nowText}
            </text>
          </g>
        )}

        <rect x={padX} y={padT} width={innerW} height={innerH} fill="transparent" onMouseMove={onMove} onMouseLeave={() => setHover(null)} />
      </svg>

      {hover !== null && (
        <Box
          sx={{
            position: 'absolute',
            top: padT,
            left: `${(xAt(hover) / width) * 100}%`,
            transform: `translateX(${hover > n / 2 ? 'calc(-100% - 10px)' : '10px'})`,
            pointerEvents: 'none',
            bgcolor: colors.background.elevated,
            border: `1px solid ${colors.border.strong}`,
            borderRadius: '8px',
            px: 1.25,
            py: 0.75,
            animation: 'cwp-fade-in 120ms ease-out both',
            whiteSpace: 'nowrap',
          }}
        >
          <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.micro, color: colors.text.secondary, display: 'block', mb: 0.25 }}>
            {formatX(labels[hover])}
          </Typography>
          <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption, color: colors.text.primary, display: 'block' }}>
            {formatY(values[hover] ?? 0)}
          </Typography>
        </Box>
      )}
    </Box>
  );
}
