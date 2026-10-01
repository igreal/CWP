import { ReactNode } from 'react';
import { Box, Typography, useMediaQuery, useTheme } from '@mui/material';
import { authPaperPaddingSx } from '../theme/surfaceStyles';
import { ThemeMenuButton } from './ThemeMenuButton';
import { brandAssets, colors, overlay, typography } from '../theme/designTokens';
import { CwpLogo } from './CwpLogo';

interface AuthSplitLayoutProps {
  children: ReactNode;
}

const monoLabelSx = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.1em',
  textTransform: 'uppercase' as const,
  color: colors.text.disabled,
};

/**
 * Acceso: panel de marca (matriz de puntos, negro OLED) + formulario.
 * La textura de puntos es el único ornamento; el resto es tipografía.
 */
export function AuthSplitLayout({ children }: AuthSplitLayoutProps) {
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up('md'));

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'grid',
        gridTemplateColumns: { xs: '1fr', md: '1.15fr 1fr' },
        bgcolor: colors.background.default,
      }}
    >
      {isDesktop && (
        <Box
          sx={{
            position: 'relative',
            minHeight: '100vh',
            borderRight: `1px solid ${colors.border.subtle}`,
            backgroundImage: `radial-gradient(${overlay(0.09)} 1px, transparent 1.2px)`,
            backgroundSize: '16px 16px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            p: 12,
          }}
        >
          <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
            <Typography sx={monoLabelSx}>{brandAssets.companyName}</Typography>
            <Typography sx={monoLabelSx}>ON-PREM · IA LOCAL</Typography>
          </Box>

          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 6, bgcolor: colors.background.default, alignSelf: 'flex-start', pr: 8, py: 4 }}>
            <CwpLogo height={88} />
            <Typography
              component="h1"
              sx={{
                fontFamily: typography.fontFamily,
                fontWeight: 300,
                fontSize: { md: '2.25rem', lg: '2.75rem' },
                lineHeight: 1.1,
                letterSpacing: '-0.01em',
                color: colors.text.primary,
                maxWidth: 520,
              }}
            >
              {brandAssets.productLongName}
            </Typography>
            <Typography sx={{ fontSize: '17px', lineHeight: 1.55, color: colors.text.secondary, maxWidth: 460 }}>
              Digital Workers gobernados: misión, reglas, permisos y trazabilidad de cada decisión.
            </Typography>
          </Box>

          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: colors.success.main }} />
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
          position: 'relative',
        }}
      >
        <Box sx={{ position: 'absolute', top: 16, right: 16 }}>
          <ThemeMenuButton />
        </Box>
        <Box
          sx={{
            width: '100%',
            maxWidth: 420,
            border: `1px solid ${colors.border.subtle}`,
            borderRadius: '12px',
            bgcolor: colors.background.default,
          }}
        >
          <Box sx={{ ...authPaperPaddingSx() }}>
            {!isDesktop && (
              <CwpLogo height={28} sx={{ mb: 6 }} />
            )}
            {children}
          </Box>
        </Box>
      </Box>
    </Box>
  );
}
