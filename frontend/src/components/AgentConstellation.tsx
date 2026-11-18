/**
 * Constelación de agentes del inbox: grafo SVG compacto.
 * - Nodos: mini-fichas ~40px (Sonny + nombre), borde coloreado por estado.
 * - Aristas tenues: miembros del mismo canal del bus (grafo permanente).
 * - Aristas animadas: mensajes recientes (24h), con dirección y color por estado.
 * Click en un nodo abre el chat con el agente.
 */
import { useMemo } from 'react';
import { Box, Typography } from '@mui/material';
import { colors, typography } from '../theme/designTokens';
import { SonnyGlyph, moodForAgent } from './sonny/Sonny';

export interface GraphNode {
  slug: string;
  nombre: string;
  estado: string;         // disponible · trabajando · en_cola · bloqueado · pausado · …
  icono?: string | null;
  /** Semilla del Sonny (avatar) del agente; si falta se usa el slug. */
  sonny?: string | null;
}
export interface GraphChannel { slug: string; nombre: string; miembros: string[]; pausado?: boolean }
export interface GraphMessage {
  codigo: string; de: string | null; para: string | null; canal: string | null;
  estado: string; tipo: string; asunto: string; en: string;
}

const STATE_COLOR: Record<string, string> = {
  trabajando: '#4FBF72',
  en_cola: '#E3A93B',
  esperando_persona: '#E3A93B',
  bloqueado: '#D71921',
  pausado: '#9A9A9A',
  sin_saldo: '#D71921',
  terminado: '#8FB3E0',
  disponible: '#5E5E5E',
};

const MSG_COLOR: Record<string, string> = {
  entregado: '#4FBF72',
  entregando: '#4FBF72',
  en_cola: '#E3A93B',
  pendiente_aprobacion: '#E3A93B',
  retenido: '#D71921',
  error: '#D71921',
};

interface Pt { x: number; y: number }

export function AgentConstellation({
  nodes,
  channels,
  messages,
  onAgentClick,
  height = 420,
}: {
  nodes: GraphNode[];
  channels: GraphChannel[];
  messages: GraphMessage[];
  onAgentClick: (slug: string) => void;
  height?: number;
}) {
  const W = 880, H = height;
  const cx = W / 2, cy = H / 2;

  const pos = useMemo(() => {
    const m = new Map<string, Pt>();
    const n = nodes.length;
    if (!n) return m;
    const rx = Math.min(W, Math.max(400, n * 100)) / 2 - 70;
    const ry = H / 2 - 80;
    nodes.forEach((node, i) => {
      const a = (i / n) * Math.PI * 2 - Math.PI / 2;
      m.set(node.slug, { x: cx + Math.cos(a) * rx, y: cy + Math.sin(a) * ry });
    });
    return m;
  }, [nodes, H]);

  // Aristas permanentes: cada canal enlaza sus miembros entre sí (cadena + lazo).
  const chanEdges = useMemo(() => {
    const out: [string, string][] = [];
    const seen = new Set<string>();
    for (const c of channels) {
      const ms = (c.miembros || []).filter((s) => pos.has(s));
      for (let i = 0; i < ms.length; i++)
        for (let j = i + 1; j < ms.length; j++) {
          const k = [ms[i], ms[j]].sort().join('|');
          if (!seen.has(k)) { seen.add(k); out.push([ms[i], ms[j]]); }
        }
    }
    return out;
  }, [channels, pos]);

  const msgEdges = useMemo(
    () => messages.filter((m) => m.de && m.para && pos.has(m.de) && pos.has(m.para)).slice(0, 40),
    [messages, pos],
  );

  if (!nodes.length) return null;

  const arc = (a: Pt, b: Pt) => {
    const mx = (a.x + b.x) / 2 + (b.y - a.y) * 0.12;
    const my = (a.y + b.y) / 2 + (a.x - b.x) * 0.12;
    return `M ${a.x} ${a.y} Q ${mx} ${my} ${b.x} ${b.y}`;
  };

  return (
    <Box sx={{ bgcolor: colors.sidebar.bg, borderRadius: '14px', overflow: 'hidden', border: `1px solid ${colors.sidebar.border}` }}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        role="img"
        aria-label="Constelación de agentes"
        style={{ display: 'block' }}
      >
        <defs>
          <marker id="arrw" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0 0 L8 4 L0 8 Z" fill="currentColor" />
          </marker>
        </defs>

        {/* canales (estables, tenues) */}
        {chanEdges.map(([a, b]) => (
          <path key={`c-${a}-${b}`} d={arc(pos.get(a)!, pos.get(b)!)} fill="none"
            stroke={colors.sidebar.border} strokeWidth="0.7" opacity={0.55} />
        ))}

        {/* mensajes recientes (animados) */}
        {msgEdges.map((m) => {
          const a = pos.get(m.de!)!, b = pos.get(m.para!)!;
          const col = MSG_COLOR[m.estado] || '#E3A93B';
          return (
            <path key={`m-${m.codigo}`} d={arc(a, b)} fill="none"
              stroke={col} strokeWidth="1.4" opacity={0.85}
              strokeDasharray="6 5" markerEnd="url(#arrw)">
              <animate attributeName="stroke-dashoffset" from="22" to="0" dur="0.9s" repeatCount="indefinite" />
            </path>
          );
        })}

        {/* nodos */}
        {nodes.map((node) => {
          const p = pos.get(node.slug)!;
          const col = STATE_COLOR[node.estado] || STATE_COLOR.disponible;
          return (
            <g key={node.slug} transform={`translate(${p.x} ${p.y})`} style={{ cursor: 'pointer' }}
              onClick={() => onAgentClick(node.slug)}>
              <circle r="34" fill={colors.sidebar.bg} stroke={col} strokeWidth="3" />
              <circle r="34" fill="none" stroke={col} strokeWidth="1" opacity="0.25" strokeDasharray="3 3" />
              <SonnyGlyph x={-27} y={-27} size={54} seed={node.sonny || node.slug}
                mood={moodForAgent(node.estado)} color={colors.sidebar.text} title={node.nombre} />
              <text textAnchor="middle" dy="50" fontSize="12" fontWeight={600}
                fill={colors.sidebar.text} fontFamily={typography.fontFamily}>
                {node.nombre.length > 22 ? `${node.nombre.slice(0, 21)}…` : node.nombre}
              </text>
              <text textAnchor="middle" dy="66" fontSize="10" fill={col}
                fontFamily={typography.fontFamily}>
                {node.estado.replace(/_/g, ' ')}
              </text>
              <title>{`${node.nombre} · ${node.estado}`}</title>
            </g>
          );
        })}
      </svg>
      <Box sx={{ display: 'flex', gap: 3, px: 4, py: 1.5, borderTop: `1px solid ${colors.sidebar.border}` }}>
        {Object.entries(STATE_COLOR).slice(0, 6).map(([k, c]) => (
          <Typography key={k} component="span" sx={{ textTransform: 'uppercase', letterSpacing: '0.08em', fontSize: '9px', color: colors.sidebar.textDisabled }}>
            <span style={{ color: c }}>●</span> {k.replace('_', ' ')}
          </Typography>
        ))}
      </Box>
    </Box>
  );
}
