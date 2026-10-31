import { ReactNode } from 'react';
import { Box, Typography, useMediaQuery, useTheme } from '@mui/material';
import { authPaperPaddingSx } from '../theme/surfaceStyles';
import { ThemeMenuButton } from './ThemeMenuButton';
import { brandAssets, colors, overlay, typography } from '../theme/designTokens';
import { CwpLogo } from './CwpLogo';
import { Sonny, type SonnyMood } from './sonny/Sonny';

interface AuthSplitLayoutProps {
  children: ReactNode;
  /** Expresión de Sonny (reacciona al formulario). */
  sonnyMood?: SonnyMood;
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
export function AuthSplitLayout({ children, sonnyMood = 'disponible' }: AuthSplitLayoutProps) {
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
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Sonny mood="disponible" size={22} />
              <Typography sx={monoLabelSx}>{brandAssets.companyName}</Typography>
            </Box>
            <Typography sx={monoLabelSx}>ON-PREM · IA LOCAL</Typography>
          </Box>

          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 6, bgcolor: colors.background.default, alignSelf: 'flex-start', pr: 8, py: 4 }}>
            <Sonny mood={sonnyMood} size={128} sx={{ ml: '-6px' }} />
            <CwpLogo height={88} />
            {brandAssets.productLongName && <Typography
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
            </Typography>}
            <Typography sx={{ fontSize: '17px', lineHeight: 1.55, color: colors.text.secondary, maxWidth: 460 }}>
              Tu empresa híbrida: empleados y digital workers maximizando productividad, seguridad y soberanía.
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
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 6 }}>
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
