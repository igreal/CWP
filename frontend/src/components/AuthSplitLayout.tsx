import { ReactNode } from 'react';
import { Box, Paper, Typography, useMediaQuery, useTheme } from '@mui/material';
import { authPaperPaddingSx } from '../theme/surfaceStyles';
import { brandAssets, colors, gradients, logoPaths, typography, typeScale } from '../theme/designTokens';
import { createAuthPaperStyles } from '../theme/utils';

interface AuthSplitLayoutProps {
  children: ReactNode;
}

export function AuthSplitLayout({ children }: AuthSplitLayoutProps) {
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up('md'));

  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1.15fr 1fr' } }}>
      {isDesktop && (
        <Box
          sx={{
            position: 'relative',
            minHeight: '100vh',
            backgroundImage: `url(${brandAssets.loginHero})`,
            backgroundSize: 'cover',
            backgroundPosition: 'center',
          }}
        >
          <Box
            sx={{
              position: 'absolute',
              inset: 0,
              background: gradients.heroOverlay,
            }}
          />
          <Box
            sx={{
              position: 'relative',
              zIndex: 1,
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              p: 4,
              color: '#fff',
            }}
          >
            <Box component="img" src={logoPaths.horizontalOnPrimary} alt="Aliseda" sx={{ height: 38, width: 'auto' }} />
            <Box sx={{ maxWidth: 440 }}>
              <Typography
                component="h1"
                sx={{
                  fontFamily: typography.fontFamilyDisplay,
                  fontWeight: typography.fontWeight.bold,
                  fontSize: { md: '3.5rem', lg: '4.25rem' },
                  lineHeight: 1.05,
                  letterSpacing: '-0.03em',
                  color: colors.logo.onPrimary,
                  textShadow: '0 2px 24px rgba(0, 0, 0, 0.35)',
                  mb: 2,
                }}
              >
                {brandAssets.productName}
              </Typography>
              <Typography
                sx={{
                  fontSize: typeScale.subtitle,
                  lineHeight: 1.5,
                  fontWeight: typography.fontWeight.medium,
                  color: 'rgba(255, 255, 255, 0.92)',
                  textShadow: '0 1px 12px rgba(0, 0, 0, 0.3)',
                  mb: 1,
                }}
              >
                Plataforma de agentes gobernados
              </Typography>
              <Typography
                sx={{
                  fontSize: typeScale.body,
                  lineHeight: 1.55,
                  color: 'rgba(255, 255, 255, 0.72)',
                  textShadow: '0 1px 8px rgba(0, 0, 0, 0.25)',
                }}
              >
                Agentes · Consulta de activos · Trazabilidad
              </Typography>
            </Box>
            <Typography variant="caption" sx={{ color: 'rgba(255, 255, 255, 0.5)' }}>
              {brandAssets.companyName}
            </Typography>
          </Box>
        </Box>
      )}

      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          bgcolor: colors.background.secondary,
          p: { xs: 2, md: 4 },
          minHeight: '100vh',
        }}
      >
        <Paper
          elevation={0}
          sx={{
            width: '100%',
            maxWidth: 440,
            ...createAuthPaperStyles(theme),
          }}
        >
          <Box sx={{ ...authPaperPaddingSx() }}>
            {!isDesktop && (
              <Box component="img" src={logoPaths.horizontal} alt="Aliseda" sx={{ height: 32, width: 'auto', mb: 2 }} />
            )}
            {children}
          </Box>
        </Paper>
      </Box>
    </Box>
  );
}
