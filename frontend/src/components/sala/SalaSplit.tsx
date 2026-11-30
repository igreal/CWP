/**
 * Split de paneles de la sala: los anchos son fracciones del ancho total (siempre
 * suman 100%), con separadores arrastrables. Por debajo del umbral el panel se
 * pliega a un raíl vertical que se expande al pulsarlo. Fracciones persistidas.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, Tooltip, Typography } from '@mui/material';
import { colors, typography } from '../../theme/designTokens';

const RAIL_W = 36;
const SNAP_W = 140;

export interface SplitPane {
  key: string;
  railLabel: string;
  node: React.ReactNode;
}

function loadFracs(key: string, count: number, fallback: number[]): number[] {
  try {
    const v = JSON.parse(localStorage.getItem(key) || 'null') as number[] | null;
    if (
      Array.isArray(v) &&
      v.length === count - 1 &&
      v.every((x) => typeof x === 'number') &&
      v[0] > 0 &&
      v[count - 2] < 1 &&
      v.every((x, i) => i === 0 || x > v[i - 1])
    ) {
      return v;
    }
  } catch {
    // valor corrupto: vuelve al reparto por defecto
  }
  return fallback;
}

function widths(fracs: number[], count: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < count; i += 1) {
    const lo = i === 0 ? 0 : fracs[i - 1];
    const hi = i === count - 1 ? 1 : fracs[i];
    out.push(hi - lo);
  }
  return out;
}

/** Devuelve al panel `idx` una fracción `want`, encogiendo a los demás a razón. */
function expandedFracs(fracs: number[], count: number, idx: number, want: number, railF: number): number[] {
  const w = widths(fracs, count);
  const rest = Math.max(want, 0) ;
  const others = w.map((_, i) => i).filter((i) => i !== idx);
  const sumOthers = others.reduce((s, i) => s + w[i], 0);
  const scale = sumOthers > 0 ? (1 - rest) / sumOthers : 0;
  const nw = w.map((v, i) => (i === idx ? rest : v * scale));
  // Ningún panel queda por debajo del raíl; el déficit lo asume el más ancho.
  for (const i of others) {
    if (nw[i] < railF) {
      const deficit = railF - nw[i];
      nw[i] = railF;
      const big = nw.reduce((b, v, j) => (j !== i && v > nw[b] ? j : b), idx);
      nw[big] = Math.max(railF, nw[big] - deficit);
    }
  }
  const out: number[] = [];
  let acc = 0;
  for (let i = 0; i < count - 1; i += 1) {
    acc += nw[i];
    out.push(acc);
  }
  return out;
}

function Divider({ onDown, active }: { onDown: (e: React.MouseEvent) => void; active: boolean }) {
  return (
    <Box
      role="separator"
      aria-orientation="vertical"
      onMouseDown={onDown}
      sx={{
        width: 9,
        flexShrink: 0,
        cursor: 'col-resize',
        display: 'grid',
        placeItems: 'center',
        '&:hover .grip, &.drag .grip': { bgcolor: colors.accent.main, opacity: 1 },
      }}
      className={active ? 'drag' : undefined}
    >
      <Box
        className="grip"
        sx={{
          width: 2,
          height: '100%',
          bgcolor: colors.border.strong,
          opacity: active ? 1 : 0.6,
          transition: 'background-color 150ms ease-out',
        }}
      />
    </Box>
  );
}

function Rail({ label, onExpand }: { label: string; onExpand: () => void }) {
  return (
    <Tooltip title={`Expandir ${label}`} placement="bottom">
      <Box
        component="button"
        onClick={onExpand}
        aria-label={`Expandir ${label}`}
        sx={{
          width: '100%',
          height: '100%',
          border: 'none',
          bgcolor: colors.background.secondary,
          cursor: 'pointer',
          p: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          pt: 1.5,
          '&:hover': { bgcolor: colors.background.button },
        }}
      >
        <Typography
          sx={{
            writingMode: 'vertical-rl',
            fontFamily: typography.fontFamilyMono,
            fontSize: typography.fontSize.micro,
            letterSpacing: '0.14em',
            textTransform: 'uppercase',
            color: colors.text.secondary,
          }}
        >
          {label}
        </Typography>
      </Box>
    </Tooltip>
  );
}

export function SalaSplit({
  panes,
  storageKey,
  defaultFracs,
}: {
  panes: SplitPane[];
  storageKey: string;
  defaultFracs: number[];
}) {
  const count = panes.length;
  const trackRef = useRef<HTMLDivElement>(null);
  const [trackW, setTrackW] = useState(0);
  const [dragging, setDragging] = useState<number | null>(null);
  const [fracs, setFracs] = useState<number[]>(() => loadFracs(storageKey, count, defaultFracs));

  useEffect(() => {
    const el = trackRef.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setTrackW(el.getBoundingClientRect().width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const startDrag = useCallback(
    (edge: number) => (e: React.MouseEvent) => {
      e.preventDefault();
      const el = trackRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const railF = RAIL_W / rect.width;
      setDragging(edge);
      const move = (ev: MouseEvent) => {
        const f = (ev.clientX - rect.left) / rect.width;
        setFracs((prev) => {
          const lo = (edge === 0 ? 0 : prev[edge - 1]) + railF;
          const hi = (edge === prev.length - 1 ? 1 : prev[edge + 1]) - railF;
          const next = prev.slice();
          next[edge] = Math.min(Math.max(f, lo), hi);
          localStorage.setItem(storageKey, JSON.stringify(next));
          return next;
        });
      };
      const up = () => {
        setDragging(null);
        document.removeEventListener('mousemove', move);
        document.removeEventListener('mouseup', up);
      };
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
    },
    [storageKey],
  );

  const expand = useCallback(
    (idx: number) => {
      setFracs((prev) => {
        const railF = trackW ? RAIL_W / trackW : 0.02;
        const next = expandedFracs(prev, count, idx, 0.3, railF);
        localStorage.setItem(storageKey, JSON.stringify(next));
        return next;
      });
    },
    [count, storageKey, trackW],
  );

  const ws = widths(fracs, count);

  return (
    <Box ref={trackRef} sx={{ display: 'flex', flex: 1, minHeight: 0, minWidth: 0 }}>
      {panes.map((p, i) => {
        const w = ws[i] * trackW;
        const collapsed = trackW > 0 && w < SNAP_W;
        return (
          <Box key={p.key} sx={{ display: 'flex', minWidth: 0, minHeight: 0, flexShrink: 0, width: trackW ? w : `${ws[i] * 100}%` }}>
            {i > 0 && <Divider onDown={startDrag(i - 1)} active={dragging === i - 1} />}
            <Box sx={{ flex: 1, minWidth: 0, minHeight: 0, display: 'flex', overflow: 'hidden' }}>
              {collapsed ? <Rail label={p.railLabel} onExpand={() => expand(i)} /> : p.node}
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}
