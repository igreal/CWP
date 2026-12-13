/**
 * Diagrama Sankey SVG sin dependencias: columnas de nodos apilados
 * verticalmente y cintas bezier proporcionales al volumen que los une.
 *
 * - El ancho se reparte entre columnas; la altura de cada nodo es
 *   proporcional a su valor (máximo de entradas/salidas).
 * - Si una columna excede `maxPerColumn`, los nodos sobrantes se
 *   agrupan en «Otros» y sus enlaces se re-etiquetan.
 * - Hover sobre un nodo resalta las cintas que lo atraviesan.
 */
import { useMemo, useState } from 'react';
import { colors, typeScale, typography } from '../../theme/designTokens';

export interface SankeyNode {
  id: string;
  label: string;
  sub?: string;
  color?: string;
}

export interface SankeyLink {
  from: string;
  to: string;
  value: number;
}

const NODE_W = 12;
const GAP = 10;
const HEADER_H = 22;
const MIN_H = 3;

interface Layout {
  cols: { title: string; nodes: Placed[] }[];
  ribbons: Ribbon[];
  width: number;
  height: number;
}

interface Placed {
  id: string;
  label: string;
  sub?: string;
  color: string;
  value: number;
  x: number;
  y: number;
  h: number;
  colIdx: number;
}

interface Ribbon {
  key: number;
  d: string;
  value: number;
  fromId: string;
  toId: string;
  fromLabel: string;
  toLabel: string;
  color: string;
}

function layout(columns: { title: string; nodes: SankeyNode[] }[],
                links: SankeyLink[], width: number, height: number,
                maxPerColumn: number, palette: string[]): Layout {
  // Valor de cada nodo = máximo entre lo que entra y lo que sale.
  const inSum = new Map<string, number>();
  const outSum = new Map<string, number>();
  links.forEach((l) => {
    outSum.set(l.from, (outSum.get(l.from) || 0) + l.value);
    inSum.set(l.to, (inSum.get(l.to) || 0) + l.value);
  });

  const colW = width / columns.length;
  const placed = new Map<string, Placed>();
  const remap = new Map<string, string>();

  const cols = columns.map((col, ci) => {
    const x = ci * colW;
    const all = col.nodes
      .map((n) => ({ ...n, value: Math.max(inSum.get(n.id) || 0, outSum.get(n.id) || 0) }))
      .sort((a, b) => b.value - a.value);
    let keep = all;
    if (all.length > maxPerColumn) {
      const rest = all.slice(maxPerColumn - 1);
      const otrosId = `__otros_${ci}`;
      rest.forEach((n) => remap.set(n.id, otrosId));
      keep = [...all.slice(0, maxPerColumn - 1),
              { id: otrosId, label: `Otros (${rest.length})`,
                value: rest.reduce((s, n) => s + n.value, 0) }];
    }
    const total = Math.max(1e-9, keep.reduce((s, n) => s + n.value, 0));
    const avail = height - HEADER_H - GAP * Math.max(0, keep.length - 1);
    let y = HEADER_H;
    const nodes = keep.map((n, i) => {
      const h = Math.max(MIN_H, (n.value / total) * avail);
      const p: Placed = {
        id: n.id, label: n.label, sub: n.sub,
        color: n.color || palette[(ci * 3 + i) % palette.length],
        value: n.value, x, y, h, colIdx: ci,
      };
      y += h + GAP;
      placed.set(n.id, p);
      return p;
    });
    return { title: col.title, nodes };
  });

  const outCursor = new Map<string, number>();
  const inCursor = new Map<string, number>();
  const ribbons: Ribbon[] = [];

  const resolve = (id: string) => placed.get(remap.get(id) || id);

  const sortedLinks = [...links].sort((a, b) => b.value - a.value);
  sortedLinks.forEach((l, i) => {
    const from = resolve(l.from);
    const to = resolve(l.to);
    if (!from || !to || from.colIdx >= to.colIdx) return;

    const scaleH = (node: Placed) => Math.max(1, node.h * (l.value / Math.max(1e-9, node.value)));
    const hF = Math.min(scaleH(from), scaleH(to));
    const yo = outCursor.get(from.id) || 0;
    const yi = inCursor.get(to.id) || 0;
    outCursor.set(from.id, yo + hF);
    inCursor.set(to.id, yi + hF);

    const sx = from.x + NODE_W;
    const sy = from.y + yo;
    const tx = to.x;
    const ty = to.y + yi;
    const mx = (sx + tx) / 2;
    ribbons.push({
      key: i,
      d: `M${sx},${sy.toFixed(1)} C${mx},${sy.toFixed(1)} ${mx},${ty.toFixed(1)} ${tx},${ty.toFixed(1)}` +
         ` L${tx},${(ty + hF).toFixed(1)} C${mx},${(ty + hF).toFixed(1)} ${mx},${(sy + hF).toFixed(1)} ${sx},${(sy + hF).toFixed(1)} Z`,
      value: l.value, fromId: from.id, toId: to.id,
      fromLabel: from.label, toLabel: to.label,
      color: from.color,
    });
  });

  return { cols, ribbons, width, height };
}

export function Sankey({
  columns,
  links,
  height = 420,
  width = 960,
  maxPerColumn = 16,
  palette,
}: {
  columns: { title: string; nodes: SankeyNode[] }[];
  links: SankeyLink[];
  height?: number;
  width?: number;
  maxPerColumn?: number;
  palette?: string[];
}) {
  const pal = palette || colors.chartPalette;
  const [hover, setHover] = useState<string | null>(null);

  const l = useMemo(
    () => layout(columns, links, width, height, maxPerColumn, pal),
    [columns, links, width, height, maxPerColumn, pal],
  );

  const dim = (r: Ribbon) =>
    hover !== null && r.fromId !== hover && r.toId !== hover;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      height={height}
      style={{ display: 'block', overflow: 'visible' }}
      role="img"
    >
      {l.cols.map((c, ci) => (
        <text key={ci} x={ci * (width / l.cols.length)}
              y={12} {...monoAttrs} fill={colors.text.secondary}>
          {c.title}
        </text>
      ))}

      {l.ribbons.map((r) => (
        <path
          key={r.key}
          d={r.d}
          fill={r.color}
          opacity={dim(r) ? 0.06 : hover ? 0.65 : 0.32}
          style={{ transition: 'opacity 150ms' }}
          onMouseEnter={() => setHover(r.fromId)}
          onMouseLeave={() => setHover(null)}
        >
          <title>{`${r.fromLabel} → ${r.toLabel}: ${r.value}`}</title>
        </path>
      ))}

      {l.cols.flatMap((c) => c.nodes.map((n) => {
        const last = n.colIdx === l.cols.length - 1;
        const tx = last ? n.x - 6 : n.x + NODE_W + 6;
        const anchor = last ? 'end' : 'start';
        const cy = n.y + Math.min(n.h, 14);
        return (
          <g key={n.id}
             onMouseEnter={() => setHover(n.id)}
             onMouseLeave={() => setHover(null)}
             opacity={hover && hover !== n.id &&
                      !l.ribbons.some((r) => (r.fromId === hover && r.toId === n.id) ||
                                             (r.toId === hover && r.fromId === n.id))
                      ? 0.35 : 1}
             style={{ transition: 'opacity 150ms' }}>
            <rect x={n.x} y={n.y} width={NODE_W} height={n.h}
                  rx={2} fill={n.color}
                  opacity={hover === null || hover === n.id ? 0.95 : 0.7} />
            <text x={tx} y={cy - 1} textAnchor={anchor}
                  fontFamily={typography.fontFamily}
                  fontSize={typeScale.caption}
                  fill={colors.text.primary}>
              {n.label}
            </text>
            <text x={tx} y={cy + 10} textAnchor={anchor} {...monoAttrs}>
              {n.sub ? `${n.sub} · ` : ''}{n.value}
            </text>
          </g>
        );
      }))}
    </svg>
  );
}

const monoAttrs = {
  fontFamily: typography.fontFamilyMono,
  fontSize: typeScale.micro,
  fill: colors.text.disabled,
} as const;
