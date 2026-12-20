/**
 * Logotipo CWP en matriz de puntos, dibujado como SVG en línea.
 *
 * Va dentro del bundle (no depende de /assets/…): se ve igual con Vite, con
 * nginx o detrás de un proxy con subruta, y no hace ninguna petición extra.
 */
import { Box, SxProps, Theme } from '@mui/material';
import { brandAssets, colors } from '../theme/designTokens';

/** Glifos 5×7: X = punto encendido. */
const GLYPHS: Record<string, string[]> = {
  K: ['X...X', 'X..X.', 'X.X..', 'XX...', 'X.X..', 'X..X.', 'X...X'],
  I: ['.XXX.', '..X..', '..X..', '..X..', '..X..', '..X..', '.XXX.'],
  R: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X.X..', 'X..X.', 'X...X'],
  L: ['X....', 'X....', 'X....', 'X....', 'X....', 'X....', 'XXXXX'],
  C: ['.XXX.', 'X...X', 'X....', 'X....', 'X....', 'X...X', '.XXX.'],
  W: ['X...X', 'X...X', 'X...X', 'X.X.X', 'X.X.X', 'X.X.X', '.X.X.'],
  P: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X....', 'X....', 'X....'],
  '2': ['.XXX.', 'X...X', '....X', '...X.', '..X..', '.X...', 'XXXXX'],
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
  /** Color de los puntos; por defecto el texto principal del tema. */
  color?: string;
  sx?: SxProps<Theme>;
}

export function CwpLogo({ height = 26, markOnly = false, color = colors.logo.main, sx }: CwpLogoProps) {
  const { dots, cols } = markOnly ? MARK : WORDMARK;
  // Hueco de una columna y el punto rojo arriba a la derecha.
  const redCol = cols + 1;
  const width = (redCol + 1) * PITCH;
  const viewHeight = 7 * PITCH;

  return (
    <Box
      component="svg"
      role="img"
      aria-label={brandAssets.productName}
      viewBox={`0 0 ${width} ${viewHeight}`}
      sx={{ height, width: (height * width) / viewHeight, display: 'block', flexShrink: 0, ...sx }}
    >
      <g fill={color}>
        {dots.map((d) => (
          <circle key={`${d.x}-${d.y}`} cx={d.x * PITCH + PITCH / 2} cy={d.y * PITCH + PITCH / 2} r={RADIUS} />
        ))}
      </g>
      <circle cx={redCol * PITCH + PITCH / 2} cy={PITCH / 2} r={RADIUS * 1.15} fill={colors.logo.dot} />
    </Box>
  );
}
