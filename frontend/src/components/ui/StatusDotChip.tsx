/**
 * Chip de estado «instrumento»: punto de color + etiqueta monoespaciada en mayúsculas.
 * `filled` rellena con el tono (p. ej. lima «te espera»); por defecto, píldora neutra.
 */
import { Box, type SxProps, type Theme } from '@mui/material';
import { colors, typeScale, typography } from '../../theme/designTokens';

export type StatusDotIntent = 'success' | 'error' | 'warning' | 'info' | 'accent' | 'neutral';

export interface StatusDotChipProps {
  label: React.ReactNode;
  intent?: StatusDotIntent;
  filled?: boolean;
  /** Punto con latido (estado en vivo). Se apaga con prefers-reduced-motion. */
  pulse?: boolean;
  title?: string;
  sx?: SxProps<Theme>;
}

function tone(intent: StatusDotIntent) {
  const b = colors.badge[intent];
  return { dot: intent === 'neutral' ? colors.text.disabled : b.main, soft: b.light, text: b.dark, contrast: b.contrastText };
}

export function StatusDotChip({ label, intent = 'neutral', filled = false, pulse = false, title, sx }: StatusDotChipProps) {
  const t = tone(intent);
  const accentFilled = filled && intent === 'accent';
  return (
    <Box
      component="span"
      title={title}
      data-intent={intent}
      sx={[
        {
          display: 'inline-flex',
          alignItems: 'center',
          gap: 0.75,
          height: 22,
          px: 1,
          borderRadius: 999,
          border: '1px solid',
          borderColor: filled ? 'transparent' : colors.border.subtle,
          bgcolor: accentFilled ? colors.accent.main : filled ? t.soft : colors.background.secondary,
          color: accentFilled ? colors.accent.contrastText : filled ? t.text : colors.text.secondary,
          fontFamily: typography.fontFamilyMono,
          fontSize: typeScale.micro,
          lineHeight: 1,
          letterSpacing: '0.06em',
          textTransform: 'uppercase',
          whiteSpace: 'nowrap',
          flexShrink: 0,
        },
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
    >
      <Box
        component="span"
        aria-hidden
        sx={{
          width: 6,
          height: 6,
          borderRadius: '50%',
          flexShrink: 0,
          bgcolor: accentFilled ? colors.accent.contrastText : t.dot,
          ...(pulse ? { animation: 'cwp-dot-pulse 1.6s ease-in-out infinite' } : {}),
        }}
      />
      {label}
    </Box>
  );
}
