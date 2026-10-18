/**
 * Kiril · Sonny: avatar de matriz de puntos de cada agente (portado de la demo «Sonny · Kiril»).
 *
 * `mood` es lo que está pasando (disponible, pensando, trabajando, te_espera…): decide la cara
 * y la animación. La variante (accesorio, estampado, color) sale de la semilla del agente.
 * Las animaciones son CSS (`sonny.css`); el parpadeo y la boca al hablar, temporizadores
 * propios. Respeta «reducir movimiento». Con `x`/`y` se puede anidar dentro de otro SVG.
 */
import { useEffect, useMemo, useReducer, useRef, useState, type CSSProperties } from 'react';
import { Box, type SxProps, type Theme } from '@mui/material';
import { colors } from '../../theme/designTokens';
import {
  GEO,
  MOODS,
  PLATFORM_SEED,
  REST,
  moodForAgent,
  moodForStep,
  moodReducer,
  sonnyPoints,
  sonnyVariant,
  type Dot,
  type MoodEvent,
  type SonnyExpression,
  type SonnyMood,
  type SonnyVariant,
} from './sonnyModel';
import './sonny.css';

export type { SonnyMood, SonnyExpression } from './sonnyModel';
export { PLATFORM_SEED, moodForAgent, moodForStep } from './sonnyModel';

const DOT_R = 0.45;
const TONE: Record<Dot['tone'], string> = {
  ink: 'var(--sonny-ink)',
  soft: 'var(--sonny-soft)',
  red: 'var(--sonny-red)',
  pink: 'var(--sonny-pink)',
  grey: 'var(--sonny-grey)',
  light: 'var(--sonny-light)',
  gold: 'var(--sonny-gold)',
};

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const on = () => setReduced(mq.matches);
    on();
    mq.addEventListener?.('change', on);
    return () => mq.removeEventListener?.('change', on);
  }, []);
  return reduced;
}

function useBlink(enabled: boolean): boolean {
  const [closed, setClosed] = useState(false);
  useEffect(() => {
    if (!enabled) return undefined;
    let t: number;
    const loop = () => {
      t = window.setTimeout(() => {
        setClosed(true);
        t = window.setTimeout(() => {
          setClosed(false);
          loop();
        }, 130);
      }, 2400 + Math.random() * 4200);
    };
    loop();
    return () => window.clearTimeout(t);
  }, [enabled]);
  return enabled && closed;
}

function useTalk(enabled: boolean, level?: number): number[] | undefined {
  const [bars, setBars] = useState([0, 0, 0, 0, 0, 0]);
  useEffect(() => {
    if (!enabled) return undefined;
    const t = window.setInterval(() => {
      const lv = level ?? 0.35 + Math.random() * 0.65;
      setBars(Array.from({ length: 6 }, (_, i) => {
        const shape = 1 - Math.abs(i - 2.5) / 3.5;
        return Math.round(3 * lv * shape * (0.5 + Math.random() * 0.5));
      }));
    }, 110);
    return () => window.clearInterval(t);
  }, [enabled, level]);
  return enabled ? bars : undefined;
}

export interface SonnyGlyphProps {
  /** Semilla: slug del agente (o «slug#variante»). Sin semilla, el Sonny de Kiril. */
  seed?: string | null;
  mood?: SonnyMood;
  /** Fuerza una expresión (por defecto, la del mood). */
  expression?: SonnyExpression;
  variant?: Partial<SonnyVariant>;
  /** Lado en px. */
  size?: number;
  /** Sin animación. */
  still?: boolean;
  /** Volumen de la boca al hablar (0–1). */
  level?: number;
  /** Color de la tinta cuando la variante no trae color propio. */
  color?: string;
  /** Posición dentro de otro SVG. */
  x?: number;
  y?: number;
  /** Texto accesible; `null` lo oculta. */
  title?: string | null;
  className?: string;
  style?: CSSProperties;
}

export function SonnyGlyph({
  seed,
  mood = 'disponible',
  expression,
  variant,
  size = 64,
  still,
  level,
  color = colors.text.primary,
  x,
  y,
  title,
  className,
  style,
}: SonnyGlyphProps) {
  const def = MOODS[mood];
  const expr = expression ?? def.expression;
  const activity = def.activity;
  const reduced = useReducedMotion();
  const animated = !still && !reduced;
  const v = useMemo(() => sonnyVariant(seed || PLATFORM_SEED, variant), [seed, variant]);
  const blink = useBlink(animated && activity !== 'off');
  const talk = useTalk(animated && activity === 'talking', level);
  const dots = useMemo(
    () =>
      sonnyPoints({
        expression: expr,
        variant: v,
        blinkClosed: blink,
        talk: activity === 'talking' ? talk ?? [0, 1, 1, 1, 1, 0] : undefined,
        extraFx: 'fx' in def ? def.fx : undefined,
      }),
    [expr, v, blink, activity, talk, def],
  );
  const groups = useMemo(() => {
    const g = { frame: [] as Dot[], heart: [] as Dot[], face: [] as Dot[], fx: [] as Dot[] };
    for (const d of dots) {
      if (d.part === 'heart') g.heart.push(d);
      else if (d.part === 'fx') g.fx.push(d);
      else if (d.part === 'eye' || d.part === 'mouth' || d.part === 'cheek') g.face.push(d);
      else g.frame.push(d);
    }
    return g;
  }, [dots]);

  const circle = (d: Dot, i: number) => (
    <circle
      key={`${d.part}-${d.x}-${d.y}-${i}`}
      cx={d.x}
      cy={d.y}
      r={DOT_R}
      fill={TONE[d.tone]}
      className={d.part === 'head' ? 'sonny-ring' : d.fx ? `sonny-fx sonny-fx--${d.fx}` : undefined}
      style={d.d !== undefined ? ({ '--d': d.d } as CSSProperties) : undefined}
    />
  );
  const label = title === null ? undefined : title ?? def.label;
  return (
    <svg
      x={x}
      y={y}
      viewBox={GEO.viewBox}
      width={size}
      height={size}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={['sonny', `sonny--${activity}`, animated ? 'sonny--animated' : 'sonny--still', className].filter(Boolean).join(' ')}
      style={{ color, ...(v.tint ? ({ '--sonny-ink': v.tint } as CSSProperties) : {}), ...style }}
    >
      {label ? <title>{label}</title> : null}
      <g className="sonny-figure">
        <g className="sonny-frame">{groups.frame.map(circle)}</g>
        <g className="sonny-face" key={expr}>
          {groups.face.map(circle)}
        </g>
        <g className="sonny-heart" style={{ transformOrigin: `${GEO.heart.x}px ${GEO.heart.y}px` }}>
          {groups.heart.map(circle)}
        </g>
      </g>
      <g className="sonny-fxs">{groups.fx.map(circle)}</g>
    </svg>
  );
}

export function Sonny({ sx, ...props }: SonnyGlyphProps & { sx?: SxProps<Theme> }) {
  return (
    <Box sx={{ display: 'inline-flex', flexShrink: 0, lineHeight: 0, ...sx }}>
      <SonnyGlyph {...props} />
    </Box>
  );
}

/**
 * Mood de una conversación a partir de sus eventos (enviado, token, tool_call, fin, error…).
 * Los moods con `until` (hecho, fallo, aprobado…) vuelven solos a «disponible».
 */
export function useSonnyMood() {
  const [state, dispatch] = useReducer((s: typeof REST, e: MoodEvent) => moodReducer(s, e), REST);
  const timer = useRef<number>();
  useEffect(() => {
    window.clearTimeout(timer.current);
    if (state.until) timer.current = window.setTimeout(() => dispatch({ type: 'reposo' }), state.until - Date.now() + 20);
    return () => window.clearTimeout(timer.current);
  }, [state]);
  return { mood: state.mood, tool: state.tool, dispatch };
}

// Compatibilidad con los nombres anteriores
export const sonnyForAgentState = moodForAgent;
export const sonnyForStepState = moodForStep;
