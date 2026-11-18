import { ReactNode } from 'react';
import { Box, Typography, useMediaQuery, useTheme } from '@mui/material';
import { colors } from '../theme/palette';
import { CwpLogo } from './CwpLogo';
import { Sonny, type SonnyMood } from './sonny/Sonny';

interface AuthSplitLayoutProps {
  children: ReactNode;
  /** Expresión de Sonny (reacciona al formulario). */
  sonnyMood?: SonnyMood;
}

const monoLabelSx = {
  fontFamily: '"SF Mono", "Menlo", monospace',
  fontSize: '11px',
  letterSpacing: '0.1em',
  textTransform: 'uppercase' as const,
  color: colors.sidebar.textDim,
};

/**
 * Acceso CWP10: panel de marca (matriz de puntos, negro #111111) + formulario.
 * Portado del layout de CWP9 con la paleta naranja.
 */
export function AuthSplitLayout({ children, sonnyMood = 'disponible' }: AuthSplitLayoutProps) {
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up('md'));

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'grid',
        gridTemplateColumns: { xs: '1fr', md: '1.15fr 1fr' },
        bgcolor: colors.surface.paper,
      }}
    >
      {isDesktop && (
        <Box
          sx={{
            position: 'relative',
            minHeight: '100vh',
            borderRight: '1px solid rgba(255,178,107,0.18)',
            bgcolor: colors.sidebar.bg,
            backgroundImage: `radial-gradient(rgba(255,178,107,0.10) 1px, transparent 1.2px)`,
            backgroundSize: '16px 16px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            p: 12,
          }}
        >
          <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Sonny mood="disponible" size={22} color={colors.accent.light} />
              <Typography sx={monoLabelSx}>Cognition Workers</Typography>
            </Box>
            <Typography sx={monoLabelSx}>ON-PREM · IA LOCAL</Typography>
          </Box>

          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 6, alignSelf: 'flex-start', pr: 8, py: 4 }}>
            <Sonny mood={sonnyMood} size={128} color={colors.surface.warm} sx={{ ml: '-6px' }} />
            <CwpLogo height={88} color={colors.surface.warm} />
            <Typography
              component="h1"
              sx={{
                fontWeight: 300,
                fontSize: { md: '2.25rem', lg: '2.75rem' },
                lineHeight: 1.1,
                letterSpacing: '-0.01em',
                color: colors.surface.warm,
                maxWidth: 520,
              }}
            >
              Cognition Workers Platform
            </Typography>
            <Typography sx={{ fontSize: '17px', lineHeight: 1.55, color: 'rgba(255,241,227,0.72)', maxWidth: 460 }}>
              Digital workers con gobierno de ciclo de vida: cada agente, cada release, cada firma.
            </Typography>
          </Box>

          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: colors.semantic.ok }} />
            <Typography sx={monoLabelSx}>Tus datos no salen de tu infraestructura</Typography>
          </Box>
        </Box>
      )}

      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          p: { xs: 2, md: 6 },
          minHeight: '100vh',
          bgcolor: colors.surface.warm,
        }}
      >
        <Box
          sx={{
            width: '100%',
            maxWidth: 420,
            border: '1px solid rgba(58,58,58,0.12)',
            borderRadius: '12px',
            bgcolor: colors.surface.paper,
          }}
        >
          <Box sx={{ p: { xs: 4, md: 6 }, display: 'flex', flexDirection: 'column', gap: 2 }}>
            {!isDesktop && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 4 }}>
                <Sonny mood={sonnyMood} size={40} />
                <CwpLogo height={28} />
              </Box>
            )}
            {children}
          </Box>
        </Box>
      </Box>
    </Box>
  );
}
