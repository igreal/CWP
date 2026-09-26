import { ReactNode } from 'react';
import { Box, Typography, useMediaQuery, useTheme } from '@mui/material';
import { authPaperPaddingSx } from '../theme/surfaceStyles';
import { brandAssets, colors, logoPaths, typography } from '../theme/designTokens';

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
            backgroundImage: 'radial-gradient(rgba(255,255,255,0.09) 1px, transparent 1.2px)',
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
            <Box
              component="img"
              src={logoPaths.horizontal}
              alt={brandAssets.productName}
              sx={{ height: { md: 72, lg: 96 }, width: 'auto', alignSelf: 'flex-start' }}
            />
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
        }}
      >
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
              <Box component="img" src={logoPaths.horizontal} alt={brandAssets.productName} sx={{ height: 28, width: 'auto', mb: 3 }} />
            )}
            {children}
          </Box>
        </Box>
      </Box>
    </Box>
  );
}
