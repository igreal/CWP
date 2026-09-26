/**
 * Estilos globales de MuiAlert — contraste legible en variantes standard/outlined/filled.
 * MUI deriva colores con darken/lighten sobre palette.*.light; rgba muy transparentes
 * producen texto casi invisible. Usamos tokens sólidos y colores explícitos.
 */

import { alpha, type ThemeOptions } from '@mui/material/styles';
import { colors } from './designTokens';

type AlertSeverity = 'success' | 'warning' | 'error' | 'info';

const alertSurface: Record<
  AlertSeverity,
  { bg: string; text: string; icon: string; border: string }
> = {
  success: {
    bg: colors.success.light,
    text: colors.success.main,
    icon: colors.success.main,
    border: alpha(colors.success.main, 0.4),
  },
  warning: {
    bg: 'rgba(227, 169, 59, 0.10)',
    text: colors.warning.main,
    icon: colors.warning.main,
    border: alpha(colors.warning.main, 0.45),
  },
  error: {
    bg: 'rgba(215, 25, 33, 0.12)',
    text: colors.error.main,
    icon: colors.error.main,
    border: alpha(colors.error.main, 0.4),
  },
  info: {
    bg: 'rgba(143, 179, 224, 0.10)',
    text: colors.info.main,
    icon: colors.info.main,
    border: alpha(colors.info.main, 0.4),
  },
};

const standardAlertSx = (severity: AlertSeverity) => {
  const surface = alertSurface[severity];
  return {
    backgroundColor: surface.bg,
    color: surface.text,
    borderLeft: `4px solid ${surface.icon}`,
    '& .MuiAlert-icon': { color: surface.icon },
    '& .MuiAlert-message': { color: surface.text },
    '& .MuiAlert-action .MuiIconButton-root': {
      color: surface.text,
      opacity: 0.72,
      '&:hover': { opacity: 1, backgroundColor: alpha(surface.icon, 0.08) },
    },
  };
};

const outlinedAlertSx = (severity: AlertSeverity) => {
  const surface = alertSurface[severity];
  return {
    backgroundColor: surface.bg,
    color: surface.text,
    border: `1px solid ${surface.border}`,
    '& .MuiAlert-icon': { color: surface.icon },
    '& .MuiAlert-message': { color: surface.text },
    '& .MuiAlert-action .MuiIconButton-root': {
      color: surface.text,
      opacity: 0.72,
      '&:hover': { opacity: 1, backgroundColor: alpha(surface.icon, 0.08) },
    },
  };
};

const filledAlertSx = (severity: AlertSeverity) => {
  const paletteColor = colors[severity];
  return {
    backgroundColor: paletteColor.main,
    color: paletteColor.contrastText,
    '& .MuiAlert-icon': { color: paletteColor.contrastText },
    '& .MuiAlert-message': { color: paletteColor.contrastText },
    '& .MuiAlert-action .MuiIconButton-root': {
      color: paletteColor.contrastText,
      opacity: 0.85,
      '&:hover': { opacity: 1, backgroundColor: alpha(paletteColor.contrastText, 0.12) },
    },
  };
};

export const getAlertComponentOverrides = (): ThemeOptions['components'] => ({
  MuiAlert: {
    styleOverrides: {
      root: {
        borderRadius: 8,
        alignItems: 'center',
      },
      icon: {
        padding: 0,
        marginRight: 12,
        display: 'flex',
        alignItems: 'center',
        alignSelf: 'center',
      },
      message: {
        padding: '10px 0',
        lineHeight: 1.5,
        display: 'flex',
        alignItems: 'center',
      },
      action: {
        alignItems: 'center',
        alignSelf: 'center',
        padding: 0,
        marginRight: -8,
      },
      standardSuccess: standardAlertSx('success'),
      standardWarning: standardAlertSx('warning'),
      standardError: standardAlertSx('error'),
      standardInfo: standardAlertSx('info'),
      outlinedSuccess: outlinedAlertSx('success'),
      outlinedWarning: outlinedAlertSx('warning'),
      outlinedError: outlinedAlertSx('error'),
      outlinedInfo: outlinedAlertSx('info'),
      filledSuccess: filledAlertSx('success'),
      filledWarning: filledAlertSx('warning'),
      filledError: filledAlertSx('error'),
      filledInfo: filledAlertSx('info'),
    },
  },
});
