/**
 * Logotipo CWP en matriz de puntos, dibujado como SVG en línea (portado de CWP9).
 * Punto de marca en naranja CWP10.
 */
import { Box, SxProps, Theme } from '@mui/material';
import { colors } from '../theme/palette';

/** Glifos 5×7: X = punto encendido. */
const GLYPHS: Record<string, string[]> = {
  K: ['X...X', 'X..X.', 'X.X..', 'XX...', 'X.X..', 'X..X.', 'X...X'],
  I: ['.XXX.', '..X..', '..X..', '..X..', '..X..', '..X..', '.XXX.'],
  R: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X.X..', 'X..X.', 'X...X'],
  L: ['X....', 'X....', 'X....', 'X....', 'X....', 'X....', 'XXXXX'],
  C: ['.XXX.', 'X...X', 'X....', 'X....', 'X....', 'X...X', '.XXX.'],
  W: ['X...X', 'X...X', 'X...X', 'X.X.X', 'X.X.X', 'X.X.X', '.X.X.'],
  P: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X....', 'X....', 'X....'],
};

const PITCH = 6;
const RADIUS = 2.4;
const GAP = 2;

type Dot = { x: number; y: number };

function layout(text: string): { dots: Dot[]; cols: number } {
  const dots: Dot[] = [];
  let col = 0;
  for (const ch of text) {
    const glyph = GLYPHS[ch];
    if (!glyph) continue;
    glyph.forEach((row, y) => {
      [...row].forEach((cell, x) => {
        if (cell === 'X') dots.push({ x: col + x, y });
      });
    });
    col += 5 + GAP;
  }
  return { dots, cols: col - GAP };
}

const WORDMARK = layout('CWP');
const MARK = layout('C');

interface CwpLogoProps {
  /** Alto en px del logotipo. */
  height?: number;
  /** Solo la «C» con el punto (favicon, espacios reducidos). */
  markOnly?: boolean;
  /** Color de los puntos; por defecto el texto principal. */
  color?: string;
  sx?: SxProps<Theme>;
}

export function CwpLogo({ height = 26, markOnly = false, color = colors.text.primary, sx }: CwpLogoProps) {
  const { dots, cols } = markOnly ? MARK : WORDMARK;
  const accentCol = cols + 1;
  const width = (accentCol + 1) * PITCH;
  const viewHeight = 7 * PITCH;

  return (
    <Box
      component="svg"
      role="img"
      aria-label="CWP"
      viewBox={`0 0 ${width} ${viewHeight}`}
      sx={{ height, width: (height * width) / viewHeight, display: 'block', flexShrink: 0, ...sx }}
    >
      <g fill={color}>
        {dots.map((d) => (
          <circle key={`${d.x}-${d.y}`} cx={d.x * PITCH + PITCH / 2} cy={d.y * PITCH + PITCH / 2} r={RADIUS} />
        ))}
      </g>
      <circle cx={accentCol * PITCH + PITCH / 2} cy={PITCH / 2} r={RADIUS * 1.15} fill={colors.accent.main} />
    </Box>
  );
}
