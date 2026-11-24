/** Atajo de teclado visible (⏎, Esc…) en monoespaciada; `onDark` para dentro de un pill negro. */
import { Box } from '@mui/material';
import { colors, overlay, typeScale, typography } from '../../theme/designTokens';

export function Kbd({ children, onDark = false }: { children: React.ReactNode; onDark?: boolean }) {
  return (
    <Box
      component="kbd"
      sx={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        minWidth: 20,
        height: 18,
        px: 0.5,
        ml: 1,
        borderRadius: '5px',
        fontFamily: typography.fontFamilyMono,
        fontSize: typeScale.micro,
        lineHeight: 1,
        color: onDark ? 'inherit' : colors.text.secondary,
        bgcolor: onDark ? 'rgba(255,255,255,0.16)' : overlay(0.04),
        border: '1px solid',
        borderColor: onDark ? 'rgba(255,255,255,0.18)' : colors.border.strong,
      }}
    >
      {children}
    </Box>
  );
}
