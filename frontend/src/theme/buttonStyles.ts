/**
 * Estilos estandarizados para CorporateButton.
 * primary: tinta (pill negro en claro, blanco en oscuro); el acento nunca rellena un CTA.
 * toolbar: delega en MuiButton outlined del tema.
 */

import { alpha } from '@mui/material/styles';
import { colors, control, isLightTheme, typography } from './designTokens';

/** Estilos base compartidos: tipografía, bordes, transiciones */
const BASE_STYLES = {
  fontFamily: typography.fontFamily,
  fontWeight: 600,
  borderRadius: isLightTheme ? `${control.radiusButton}px` : 2.5,
  boxShadow: 'none',
  textTransform: 'none' as const,
  transition: 'all 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
  '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
    color: 'inherit',
  },
};

/** Deshabilitado: texto y fondo grises, sin hover (tendencias 2024-2025) */
const DISABLED_STYLES = {
  '&.Mui-disabled': {
    backgroundColor: colors.neutral.light,
    color: `${colors.text.disabled} !important`,
    WebkitTextFillColor: `${colors.text.disabled} !important`,
    borderColor: colors.neutral.main,
    cursor: 'not-allowed',
    opacity: 0.9,
    '&:hover': {
      backgroundColor: colors.neutral.light,
      transform: 'none',
      boxShadow: 'none',
    },
    '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
      color: `${colors.text.disabled} !important`,
    },
  },
};

export type CorporateButtonVariant = 'primary' | 'cancel' | 'destructive' | 'warning';

/** Tonalidad semántica para presets de filtro con estado activo/inactivo (p. ej. alarmas). */
export type FilterPresetTone = 'neutral' | 'error' | 'warning' | 'success' | 'default';

/** Radio píldora para presets de filtro (altura densa 32px → 16px). */
export const CORPORATE_FILTER_PRESET_PILL_RADIUS_PX = 16;

const FILTER_PRESET_PILL_SX = {
  borderRadius: `${CORPORATE_FILTER_PRESET_PILL_RADIUS_PX}px`,
  minHeight: 32,
  fontWeight: typography.fontWeight.regular,
  textTransform: 'none' as const,
  boxShadow: 'none',
  px: 1.5,
  py: 0.25,
};

function filterPresetToneColors(tone: FilterPresetTone) {
  switch (tone) {
    case 'error':
      return { main: colors.error.main, contrast: colors.error.contrastText };
    case 'warning':
      return { main: colors.warning.main, contrast: colors.warning.contrastText, text: colors.warning.main };
    case 'success':
      return { main: colors.success.main, contrast: colors.success.contrastText };
    case 'default':
      return { main: colors.text.primary, contrast: colors.primary.contrastText };
    case 'neutral':
    default:
      return { main: colors.primary.main, contrast: colors.primary.contrastText };
  }
}

/**
 * Presets de filtro en toolbar: píldora, distinto de acciones toolbar (Refrescar, Importar).
 * - `active` undefined → atajo de acción (p. ej. «Últimos 7 días»): fondo suave permanente.
 * - `active` boolean → conmutador (p. ej. estados de alarma): filled si true, outlined si false.
 */
export function getCorporateButtonFilterPresetStyles(
  tone: FilterPresetTone = 'neutral',
  active: boolean | undefined,
  isDark: boolean
) {
  const { main, contrast, text } = filterPresetToneColors(tone);
  const labelColor = text ?? main;

  if (active === undefined) {
    return {
      ...FILTER_PRESET_PILL_SX,
      border: `1px solid ${alpha(main, isDark ? 0.28 : 0.18)}`,
      backgroundColor: alpha(main, isDark ? 0.12 : 0.06),
      color: labelColor,
      '&:hover:not(.Mui-disabled)': {
        backgroundColor: alpha(main, isDark ? 0.2 : 0.1),
        borderColor: alpha(main, isDark ? 0.4 : 0.28),
        boxShadow: 'none',
      },
      '&.Mui-disabled': {
        opacity: 0.55,
        color: colors.text.disabled,
        borderColor: colors.neutral.main,
        backgroundColor: colors.neutral.light,
      },
    };
  }

  if (active) {
    return {
      ...FILTER_PRESET_PILL_SX,
      border: `1px solid ${main}`,
      backgroundColor: main,
      color: `${contrast} !important`,
      WebkitTextFillColor: `${contrast} !important`,
      '&:hover:not(.Mui-disabled)': {
        backgroundColor: main,
        filter: 'brightness(0.92)',
        boxShadow: 'none',
      },
      '&.Mui-disabled': {
        opacity: 0.55,
        backgroundColor: colors.neutral.main,
        color: colors.text.disabled,
        borderColor: colors.neutral.main,
      },
    };
  }

  return {
    ...FILTER_PRESET_PILL_SX,
    border: `1px solid ${tone === 'default' ? colors.border.subtle : alpha(main, isDark ? 0.45 : 0.35)}`,
    backgroundColor: 'transparent',
    color: labelColor,
    '&:hover:not(.Mui-disabled)': {
      backgroundColor: alpha(main, isDark ? 0.12 : 0.06),
      borderColor: alpha(main, isDark ? 0.55 : 0.45),
      boxShadow: 'none',
    },
    '&.Mui-disabled': {
      opacity: 0.55,
      color: colors.text.disabled,
      borderColor: colors.neutral.main,
    },
  };
}

/**
 * Estilos por variante de CorporateButton
 * - primary: CTA principal (naranja corporativo)
 * - cancel: secundario en modales
 * - destructive / warning: acciones de riesgo
 */
export const getCorporateButtonStyles = (variant: CorporateButtonVariant) => {
  const base = { ...BASE_STYLES, ...DISABLED_STYLES };

  switch (variant) {
    case 'primary':
      return {
        ...base,
        backgroundColor: colors.primary.main,
        color: `${colors.primary.contrastText} !important`,
        WebkitTextFillColor: `${colors.primary.contrastText} !important`,
        border: 'none',
        boxShadow: 'none',
        '&:hover:not(.Mui-disabled)': {
          backgroundColor: colors.primary.dark,
          boxShadow: 'none',
          transform: 'none',
        },
        '&.Mui-disabled': {
          ...base['&.Mui-disabled'],
          backgroundColor: colors.neutral.light,
          color: `${colors.text.disabled} !important`,
          WebkitTextFillColor: `${colors.text.disabled} !important`,
        },
      };

    case 'cancel':
      /** Secundario en modales y listados: borde primario suave (sin magenta de acento) */
      return {
        ...base,
        backgroundColor: alpha(colors.primary.main, 0.04),
        border: `1px solid ${alpha(colors.primary.main, 0.28)}`,
        color: colors.primary.main,
        '&:hover:not(.Mui-disabled)': {
          backgroundColor: alpha(colors.primary.main, 0.09),
          borderColor: alpha(colors.primary.main, 0.42),
        },
      };

    case 'destructive':
      return {
        ...base,
        backgroundColor: alpha(colors.error.main, 0.08),
        border: `1px solid ${alpha(colors.error.main, 0.2)}`,
        color: colors.error.main,
        '&:hover:not(.Mui-disabled)': {
          backgroundColor: alpha(colors.error.main, 0.15),
          borderColor: alpha(colors.error.main, 0.4),
        },
        '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
          color: colors.error.main,
        },
      };

    case 'warning':
      return {
        ...base,
        backgroundColor: alpha(colors.warning.main, 0.08),
        border: `1px solid ${alpha(colors.warning.main, 0.2)}`,
        color: colors.warning.dark,
        '&:hover:not(.Mui-disabled)': {
          backgroundColor: alpha(colors.warning.main, 0.15),
          borderColor: alpha(colors.warning.main, 0.4),
        },
        '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
          color: colors.warning.dark,
        },
      };

    default:
      return base;
  }
};

/** Variante destructive "filled" para diálogos de confirmación (Eliminar, Desactivar) */
export const getCorporateButtonDestructiveFilledStyles = () => ({
  ...BASE_STYLES,
  ...DISABLED_STYLES,
  backgroundColor: colors.error.main,
  color: colors.error.contrastText,
  border: 'none',
  '&:hover:not(.Mui-disabled)': {
    backgroundColor: colors.error.dark,
    boxShadow: `0 4px 14px ${alpha(colors.error.main, 0.35)}`,
  },
});

export const getCorporateButtonWarningFilledStyles = () => ({
  ...BASE_STYLES,
  ...DISABLED_STYLES,
  backgroundColor: colors.warning.main,
  color: colors.warning.contrastText,
  border: 'none',
  '&:hover:not(.Mui-disabled)': {
    backgroundColor: colors.warning.dark,
    boxShadow: `0 4px 14px ${alpha(colors.warning.main, 0.35)}`,
  },
});
