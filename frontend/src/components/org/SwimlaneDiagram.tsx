/**
 * Diagrama de carriles autogenerado a partir de los pasos de un proceso.
 *
 * Columnas por capa (camino más largo desde el inicio), una fila por carril.
 * Cada nodo lleva su tipo, el medidor de autonomía (hoy → objetivo) y un punto rojo
 * cuando el paso rompe una regla o necesita un digital worker que no existe.
 */
import React, { useMemo } from 'react';
import { Box, Stack } from '@mui/material';
import { colors, typography } from '../../theme/designTokens';
import type { Lane, ProcessDetail, ProcessStepOut, StepKind } from '../../types/org';
import { MonoLabel } from './orgUi';

const LABEL_W = 184;
const COL_W = 146;
const NODE_W = 124;
const NODE_H = 60;
const LANE_H = 128;
const PAD_X = 20;

const KIND_LABEL: Record<StepKind, string> = {
  inicio: 'Inicio',
  tarea: 'Tarea',
  accion: 'Sistema',
  decision: 'Decisión',
  espera: 'Espera',
  aprobacion: 'Aprobación',
  fin: 'Fin',
};

const LANE_KIND_LABEL: Record<string, string> = {
  humano: 'Persona',
  agente: 'Digital worker',
  sistema: 'Sistema',
  externo: 'Externo',
};

export function wrapText(text: string, maxChars: number, maxLines: number): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const out: string[] = [];
  let line = '';
  for (const w of words) {
    const candidate = line ? `${line} ${w}` : w;
    if (candidate.length <= maxChars) {
      line = candidate;
    } else {
      if (line) out.push(line);
      line = w.length > maxChars ? `${w.slice(0, maxChars - 1)}…` : w;
    }
    if (out.length === maxLines) break;
  }
  if (line && out.length < maxLines) out.push(line);
  if (out.length === maxLines && words.join(' ').length > out.join(' ').length) {
    const last = out[maxLines - 1];
    out[maxLines - 1] = last.length >= maxChars ? `${last.slice(0, maxChars - 1)}…` : `${last}…`;
  }
  return out;
}

type Placed = { step: ProcessStepOut; col: number; row: number; cx: number; cy: number };

export function layoutProcess(process: Pick<ProcessDetail, 'steps' | 'edges' | 'lanes'>) {
  const lanes: Lane[] = [...process.lanes];
  const laneIndex = new Map(lanes.map((l, i) => [l.key, i]));
  const needsOrphanLane = process.steps.some((s) => !s.lane_key || !laneIndex.has(s.lane_key));
  if (needsOrphanLane) {
    laneIndex.set('__none__', lanes.length);
    lanes.push({ key: '__none__', name: 'Sin carril', kind: 'humano' });
  }
  const order = new Map(process.steps.map((s, i) => [s.key, i]));
  const preds = new Map<string, string[]>();
  for (const e of process.edges) {
    // Solo aristas hacia delante: los retornos no empujan columnas.
    if ((order.get(e.to) ?? 0) <= (order.get(e.from) ?? 0)) continue;
    preds.set(e.to, [...(preds.get(e.to) ?? []), e.from]);
  }
  const col = new Map<string, number>();
  const occupied = new Set<string>();
  for (const s of process.steps) {
    const row = laneIndex.get(s.lane_key && laneIndex.has(s.lane_key) ? s.lane_key : '__none__') ?? 0;
    let c = Math.max(0, ...(preds.get(s.key) ?? []).map((p) => (col.get(p) ?? 0) + 1));
    while (occupied.has(`${c}:${row}`)) c += 1;
    occupied.add(`${c}:${row}`);
    col.set(s.key, c);
  }
  const placed: Placed[] = process.steps.map((s) => {
    const row = laneIndex.get(s.lane_key && laneIndex.has(s.lane_key) ? s.lane_key : '__none__') ?? 0;
    const c = col.get(s.key) ?? 0;
    return {
      step: s,
      col: c,
      row,
      cx: LABEL_W + PAD_X + c * COL_W + COL_W / 2,
      cy: row * LANE_H + LANE_H / 2 - 10,
    };
  });
  const cols = Math.max(1, ...placed.map((p) => p.col + 1));
  return {
    lanes,
    placed,
    width: LABEL_W + PAD_X * 2 + cols * COL_W,
    height: Math.max(1, lanes.length) * LANE_H,
  };
}

type Props = {
  process: ProcessDetail;
  selectedKey?: string | null;
  onSelect?: (key: string) => void;
};

export function SwimlaneDiagram({ process, selectedKey, onSelect }: Props) {
  const { lanes, placed, width, height } = useMemo(() => layoutProcess(process), [process]);
  const byKey = useMemo(() => new Map(placed.map((p) => [p.step.key, p])), [placed]);
  const laneByKey = useMemo(() => new Map(process.lanes.map((l) => [l.key, l])), [process.lanes]);
  const markerId = `arrow-${process.id}`;

  const flagged = (s: ProcessStepOut) => {
    if (s.eval?.needs_dw) return 'Digital worker por construir';
    const lane = s.lane_key ? laneByKey.get(s.lane_key) : undefined;
    if (s.kind === 'aprobacion' && lane?.kind === 'agente') return 'Aprobación en carril de agente: debe darla una persona';
    return null;
  };

  return (
    <Box
      sx={{
        display: 'flex',
        border: `1px solid ${colors.border.subtle}`,
        borderRadius: '12px',
        bgcolor: colors.background.default,
        overflow: 'hidden',
      }}
    >
      {/* Columna de carriles fija: sigue visible al desplazar el diagrama. */}
      <svg width={LABEL_W} height={height} aria-hidden style={{ display: 'block', flexShrink: 0, fontFamily: typography.fontFamily }}>
        {lanes.map((l, i) => (
          <g key={l.key}>
            <rect x={0} y={i * LANE_H} width={LABEL_W} height={LANE_H} fill={i % 2 ? colors.background.default : colors.background.paper} />
            <line x1={0} x2={LABEL_W} y1={(i + 1) * LANE_H} y2={(i + 1) * LANE_H} stroke={colors.border.subtle} />
            <line x1={LABEL_W - 0.5} x2={LABEL_W - 0.5} y1={i * LANE_H} y2={(i + 1) * LANE_H} stroke={colors.border.strong} />
            <LaneLabel lane={laneByKey.get(l.key) ?? l} y={i * LANE_H} />
          </g>
        ))}
      </svg>
      <Box sx={{ overflowX: 'auto', flex: 1, minWidth: 0 }}>
      <svg
        width={width - LABEL_W}
        height={height}
        viewBox={`${LABEL_W} 0 ${width - LABEL_W} ${height}`}
        role="img"
        aria-label={`Diagrama de carriles de ${process.name}`}
        style={{ display: 'block', fontFamily: typography.fontFamily }}
      >
        <defs>
          <marker id={markerId} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill={colors.text.secondary} />
          </marker>
        </defs>

        {/* Carriles */}
        {lanes.map((l, i) => (
          <g key={l.key}>
            <rect x={0} y={i * LANE_H} width={width} height={LANE_H} fill={i % 2 ? colors.background.default : colors.background.paper} />
            <line x1={0} x2={width} y1={(i + 1) * LANE_H} y2={(i + 1) * LANE_H} stroke={colors.border.subtle} />
          </g>
        ))}

        {/* Aristas */}
        {process.edges.map((e, i) => {
          const a = byKey.get(e.from);
          const b = byKey.get(e.to);
          if (!a || !b) return null;
          const half = (p: Placed) => (p.step.kind === 'inicio' || p.step.kind === 'fin' ? 14 : NODE_W / 2);
          let d: string;
          let lx: number;
          let ly: number;
          if (b.cx > a.cx) {
            const x1 = a.cx + half(a);
            const x2 = b.cx - half(b);
            const mid = x2 - 18;
            d = a.cy === b.cy ? `M ${x1} ${a.cy} H ${x2}` : `M ${x1} ${a.cy} H ${mid} V ${b.cy} H ${x2}`;
            lx = x2 - 6;
            ly = b.cy - 7;
          } else {
            const yb = Math.max(a.row, b.row) * LANE_H + LANE_H - 8;
            d = `M ${a.cx} ${a.cy + NODE_H / 2} V ${yb} H ${b.cx} V ${b.cy + NODE_H / 2 + 14}`;
            lx = (a.cx + b.cx) / 2;
            ly = yb - 4;
          }
          return (
            <g key={`${e.from}-${e.to}-${i}`}>
              <path d={d} fill="none" stroke={colors.text.disabled} strokeWidth={1.2} markerEnd={`url(#${markerId})`} />
              {e.label ? (
                <text
                  x={lx}
                  y={ly}
                  textAnchor={b.cx > a.cx ? 'end' : 'middle'}
                  fontFamily={typography.fontFamilyMono}
                  fontSize={9.5}
                  letterSpacing="0.06em"
                  fill={colors.text.primary}
                >
                  {e.label.toUpperCase()}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* Nodos */}
        {placed.map((p) => (
          <StepNode
            key={p.step.key}
            p={p}
            selected={selectedKey === p.step.key}
            flag={flagged(p.step)}
            onClick={onSelect ? () => onSelect(p.step.key) : undefined}
          />
        ))}
      </svg>
      </Box>
    </Box>
  );
}

function LaneLabel({ lane, y }: { lane: Lane; y: number }) {
  const lines = wrapText(lane.name, 22, 2);
  return (
    <g>
      <text x={16} y={y + 30} fontFamily={typography.fontFamilyMono} fontSize={9.5} letterSpacing="0.08em" fill={colors.text.secondary}>
        {(LANE_KIND_LABEL[lane.kind] ?? lane.kind).toUpperCase()}
      </text>
      {lane.kind === 'agente' && <circle cx={LABEL_W - 18} cy={y + 27} r={3.5} fill={colors.text.primary} />}
      {lines.map((ln, i) => (
        <text key={i} x={16} y={y + 50 + i * 17} fontSize={13} fill={colors.text.primary}>
          {ln}
        </text>
      ))}
      {lane.position_title && lane.position_title !== lane.name ? (
        <text x={16} y={y + 50 + lines.length * 17 + 2} fontSize={10.5} fill={colors.text.secondary}>
          {wrapText(lane.position_title, 26, 1)[0]}
        </text>
      ) : null}
    </g>
  );
}

function StepNode({
  p,
  selected,
  flag,
  onClick,
}: {
  p: Placed;
  selected: boolean;
  flag: string | null;
  onClick?: () => void;
}) {
  const { step: s, cx, cy } = p;
  const stroke = selected ? colors.text.primary : s.kind === 'aprobacion' ? colors.text.secondary : colors.border.strong;
  const x = cx - NODE_W / 2;
  const y = cy - NODE_H / 2;
  const abandoned = s.dara === 'abandonar';
  const title = [
    `${KIND_LABEL[s.kind]} · ${s.name}`,
    s.dara ? `DARA: ${s.dara}` : '',
    s.eval ? `Autonomía ${s.eval.current_level} → ${s.eval.target_level}` : '',
    s.agent ? `DW: ${s.agent.name}` : '',
    s.sla ? `SLA: ${s.sla}` : '',
    flag ?? '',
  ]
    .filter(Boolean)
    .join('\n');

  const common = {
    onClick,
    style: { cursor: onClick ? 'pointer' : 'default' },
    role: onClick ? 'button' : undefined,
    tabIndex: onClick ? 0 : undefined,
    onKeyDown: onClick
      ? (e: React.KeyboardEvent) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onClick();
          }
        }
      : undefined,
  };

  if (s.kind === 'inicio' || s.kind === 'fin') {
    const lines = wrapText(s.name, 18, 2);
    return (
      <g {...common}>
        <title>{title}</title>
        <circle cx={cx} cy={cy} r={13} fill={s.kind === 'inicio' ? colors.text.primary : colors.background.default} stroke={selected ? colors.text.primary : colors.text.secondary} strokeWidth={s.kind === 'fin' ? 3 : 1} />
        {lines.map((ln, i) => (
          <text key={i} x={cx} y={cy + 30 + i * 13} textAnchor="middle" fontSize={10.5} fill={colors.text.secondary}>
            {ln}
          </text>
        ))}
      </g>
    );
  }

  const lines = wrapText(s.name, s.kind === 'decision' ? 16 : 19, s.kind === 'decision' ? 2 : 3);
  const kindLine = s.kind === 'espera' && s.sla ? `Espera · ${s.sla}` : KIND_LABEL[s.kind];
  const textStart = cy - ((lines.length - 1) * 12) / 2;

  let shape: React.ReactNode;
  if (s.kind === 'decision') {
    shape = (
      <polygon
        points={`${cx},${y - 6} ${x + NODE_W},${cy} ${cx},${y + NODE_H + 6} ${x},${cy}`}
        fill={colors.background.paper}
        stroke={stroke}
        strokeWidth={selected ? 1.6 : 1}
      />
    );
  } else {
    shape = (
      <rect
        x={x}
        y={y}
        width={NODE_W}
        height={NODE_H}
        rx={s.kind === 'espera' ? NODE_H / 2 : s.kind === 'accion' ? 2 : 8}
        fill={colors.background.paper}
        stroke={stroke}
        strokeWidth={selected ? 1.6 : s.kind === 'aprobacion' ? 2 : 1}
        strokeDasharray={s.kind === 'accion' ? '4 3' : undefined}
      />
    );
  }

  const cur = s.eval?.current_level ?? 0;
  const tgt = s.eval?.target_level ?? 0;

  return (
    <g {...common} opacity={abandoned ? 0.45 : 1}>
      <title>{title}</title>
      {shape}
      <text
        x={cx}
        y={s.kind === 'decision' ? y - 12 : y - 7}
        textAnchor="middle"
        fontFamily={typography.fontFamilyMono}
        fontSize={8.5}
        letterSpacing="0.08em"
        fill={colors.text.secondary}
      >
        {kindLine.toUpperCase()}
      </text>
      {lines.map((ln, i) => (
        <text
          key={i}
          x={cx}
          y={textStart + i * 12 + 4}
          textAnchor="middle"
          fontSize={10.5}
          fill={colors.text.primary}
          textDecoration={abandoned ? 'line-through' : undefined}
        >
          {ln}
        </text>
      ))}
      {/* Autonomía: 5 puntos bajo el nodo */}
      {s.eval && s.dara !== 'abandonar' && (
        <g>
          {[1, 2, 3, 4, 5].map((d) => {
            const filled = d <= cur;
            const ring = !filled && d <= tgt;
            return (
              <circle
                key={d}
                cx={cx - 24 + (d - 1) * 12}
                cy={y + NODE_H + (s.kind === 'decision' ? 18 : 12)}
                r={3}
                fill={filled ? colors.text.primary : 'none'}
                stroke={filled || ring ? colors.text.primary : colors.border.strong}
                strokeWidth={ring ? 1.4 : 1}
                opacity={filled ? 1 : ring ? 0.75 : 0.6}
              />
            );
          })}
        </g>
      )}
      {s.agent && (
        <text
          x={cx}
          y={y + NODE_H + (s.kind === 'decision' ? 34 : 28)}
          textAnchor="middle"
          fontFamily={typography.fontFamilyMono}
          fontSize={8.5}
          fill={colors.text.secondary}
        >
          {wrapText(s.agent.name, 22, 1)[0]}
        </text>
      )}
      {flag && <circle cx={x + NODE_W - 2} cy={y + 2} r={5} fill={colors.accent.main} stroke={colors.background.default} strokeWidth={2} />}
    </g>
  );
}

export function SwimlaneLegend() {
  const item = (shape: React.ReactNode, label: string) => (
    <Stack direction="row" spacing={1.5} alignItems="center" key={label}>
      <svg width={28} height={18} aria-hidden>
        {shape}
      </svg>
      <MonoLabel sx={{ fontSize: '10px' }}>{label}</MonoLabel>
    </Stack>
  );
  const st = { fill: 'none', stroke: colors.text.secondary };
  return (
    <Stack direction="row" spacing={4} flexWrap="wrap" useFlexGap sx={{ rowGap: 2 }}>
      {item(<rect x={2} y={3} width={24} height={12} rx={3} {...st} />, 'Tarea')}
      {item(<rect x={2} y={3} width={24} height={12} rx={1} {...st} strokeDasharray="3 2" />, 'Acción de sistema')}
      {item(<polygon points="14,1 26,9 14,17 2,9" {...st} />, 'Decisión')}
      {item(<rect x={2} y={3} width={24} height={12} rx={6} {...st} />, 'Espera')}
      {item(<rect x={2} y={3} width={24} height={12} rx={3} fill="none" stroke={colors.text.primary} strokeWidth={2} />, 'Aprobación')}
      {item(
        <g>
          <circle cx={6} cy={9} r={3} fill={colors.text.primary} />
          <circle cx={14} cy={9} r={3} fill="none" stroke={colors.text.secondary} />
          <circle cx={22} cy={9} r={3} fill="none" stroke={colors.border.strong} />
        </g>,
        'Autonomía hoy · objetivo',
      )}
      {item(<circle cx={14} cy={9} r={5} fill={colors.accent.main} />, 'DW por construir / regla CWM')}
    </Stack>
  );
}
