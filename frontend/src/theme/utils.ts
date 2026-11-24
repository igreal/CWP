/**
 * Utilidades para trabajar con el tema CWP.
 */

import { Theme } from '@mui/material/styles';
import { cardShadow, cardShadowHover, fontSizePx, control, isLightTheme } from './designTokens';

export const getAccentColor = (theme: Theme) => theme.custom.colors.accent.main;

export const getAccentSecondaryColor = (theme: Theme) => theme.custom.colors.accentSecondary.main;

export const getPrimaryGradient = (theme: Theme) => theme.custom.gradients.primary;

export const getAccentGradient = (theme: Theme) => theme.custom.gradients.accent;

export const getLogoPath = (
  theme: Theme,
  format: 'horizontal' | 'mobile' | 'vertical' | 'light' | 'dark' = 'horizontal'
) => {
  const paths = theme.custom.logoPaths;
  if (format === 'mobile') return paths.mobile ?? paths.horizontal;
  if (format === 'vertical') return paths.vertical ?? paths.horizontal;
  if (format === 'light' || format === 'dark' || format === 'horizontal') {
    return paths.horizontal ?? paths.dark;
  }
  return paths.horizontal ?? paths.dark;
};

export const createCardStyles = (theme: Theme) => ({
  borderRadius: `${isLightTheme ? control.radiusCard : control.radiusPanel}px`,
  boxShadow: cardShadow,
  border: `1px solid ${theme.custom.colors.border?.subtle ?? theme.custom.colors.neutral.main}`,
  '&:hover': {
    borderColor: theme.custom.colors.neutral.dark,
    boxShadow: cardShadowHover,
  },
});

export const createInputStyles = (_theme: Theme) => ({});

export const createAuthPaperStyles = (theme: Theme) => {
  const custom = (theme as any).custom;
  const borderColor = custom?.colors?.border?.subtle ?? custom?.colors?.neutral?.main ?? theme.palette.divider;
  return {
    position: 'relative' as const,
    zIndex: 1,
    borderRadius: `${control.radiusPanel}px`,
    backgroundColor: theme.palette.background.paper,
    border: `1px solid ${borderColor}`,
    boxShadow: theme.shadows[1],
  };
};

export const createBackgroundContainerStyles = (
  _theme: Theme,
  backgroundImage: string,
  useFallback: boolean,
  fallbackGradient: string
) => ({
  minHeight: '100vh',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  position: 'relative' as const,
  backgroundImage: useFallback ? 'none' : `url(${backgroundImage})`,
  backgroundColor: useFallback ? undefined : 'transparent',
  background: useFallback ? fallbackGradient : undefined,
  backgroundSize: 'cover',
  backgroundPosition: 'center',
  backgroundRepeat: 'no-repeat',
  '&::before': {
    content: '""',
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: useFallback ? 'transparent' : 'rgba(0, 0, 0, 0.32)',
    zIndex: 0,
    pointerEvents: 'none',
  },
});

export const createGradientTitleStyles = (theme: Theme) => ({
  fontFamily: theme.custom.typography.fontFamilyDisplay,
  fontSize: fontSizePx(theme.custom.typography.fontSize?.display ?? '32px'),
  fontWeight: 700,
  fontStyle: 'italic' as const,
  lineHeight: theme.custom.typography.lineHeight?.display ?? 1.25,
  letterSpacing: '-0.01em',
  color: theme.palette.text.primary,
});

export const createPrimaryActionButtonStyles = (theme: Theme) => {
  const custom = (theme as any).custom;
  const accent = custom?.colors?.accent ?? theme.palette.primary;
  return {
    backgroundColor: accent.main,
    color: accent.contrastText ?? '#fff',
    boxShadow: 'none',
    borderRadius: theme.shape.borderRadius,
    '&:hover': {
      backgroundColor: accent.dark ?? accent.main,
      boxShadow: 'none',
    },
  };
};

export const createIconContainerStyles = (theme: Theme, color: 'accent' | 'success' | 'accentSecondary') => {
  const customTheme = theme as any;
  const colorMap = {
    accent: customTheme.custom?.colors?.accent?.main || theme.palette.primary.main,
    success: customTheme.custom?.colors?.success?.main || theme.palette.success.main,
    accentSecondary: customTheme.custom?.colors?.accentSecondary?.main || theme.palette.secondary.main,
  };

  return {
    p: 1,
    borderRadius: theme.shape.borderRadius,
    backgroundColor: colorMap[color],
    color: 'white',
    mr: 2,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
  };
};

export const createGradientCardStyles = (theme: Theme) => ({
  background: theme.palette.background.paper,
});
