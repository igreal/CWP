/**
 * Tema CWP · línea «Instrumento» (oscuro OLED, estilo Nothing)
 */

import { createTheme, ThemeOptions } from '@mui/material/styles';
import { ACTIVE_THEME_MODE, isLightTheme, overlay, colors, typography, shape, shadows, cardShadow, gradients, logoPaths, spacing, fontSizePx, control, table, page, typeScaleCssVars } from './designTokens';
import {
  getInteractiveComponentOverrides,
  getCorporateOutlinedLabelSx,
  getCorporateOutlinedNotchLegendSx,
  multilineOutlinedInputSx,
} from './interactiveControls';
import { getAlertComponentOverrides } from './alertStyles';

type PaletteMode = 'light' | 'dark';

/** Cabeceras de tabla en claro: etiqueta mono en mayúsculas (estética de referencia). */
const monoLabelHeadSx = {
  fontFamily: typography.fontFamilyMono,
  fontWeight: typography.fontWeight.regular,
  textTransform: 'uppercase' as const,
  letterSpacing: '0.06em',
  color: colors.text.secondary,
};
const px = fontSizePx;
const lh = typography.lineHeight;
const fs = typography.fontSize;
const radiusSm = shape.borderRadius.small;

const typographyConfig: ThemeOptions['typography'] = {
  fontFamily: typography.fontFamily,
  fontSize: px(fs.body),
  h1: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.h1),
    fontWeight: typography.fontWeight.regular,
    letterSpacing: '-0.01em',
    color: colors.text.primary,
    lineHeight: lh.heading,
  },
  h2: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.h2),
    fontWeight: page.titleFontWeight,
    letterSpacing: page.titleLetterSpacing,
    color: colors.text.primary,
    lineHeight: lh.page,
  },
  h3: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.h3),
    fontWeight: typography.fontWeight.semibold,
    color: colors.text.primary,
    lineHeight: lh.subheading,
  },
  h4: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.h4),
    fontWeight: typography.fontWeight.semibold,
    color: colors.text.primary,
    lineHeight: lh.section,
  },
  h5: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.h5),
    fontWeight: typography.fontWeight.medium,
    color: colors.text.secondary,
    lineHeight: lh.body,
  },
  h6: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.medium,
    color: colors.text.secondary,
    lineHeight: lh.body,
  },
  body1: {
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.regular,
    color: colors.text.primary,
    lineHeight: lh.body,
  },
  body2: {
    fontSize: px(fs.small),
    fontWeight: typography.fontWeight.regular,
    color: colors.text.secondary,
    lineHeight: lh.small,
  },
  button: {
    fontFamily: typography.fontFamilyMono,
    textTransform: 'uppercase',
    letterSpacing: '0.06em',
    fontWeight: typography.fontWeight.regular,
    fontSize: px(fs.caption),
    lineHeight: lh.tight,
  },
  caption: {
    fontSize: px(fs.caption),
    lineHeight: lh.small,
    color: colors.text.secondary,
  },
  overline: {
    fontFamily: typography.fontFamilyMono,
    fontSize: px(fs.eyebrow),
    fontWeight: typography.fontWeight.regular,
    letterSpacing: page.eyebrowLetterSpacing,
    lineHeight: lh.tight,
    textTransform: 'uppercase',
    color: colors.text.disabled,
  },
  subtitle1: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.medium,
    lineHeight: lh.body,
    color: colors.text.primary,
  },
  subtitle2: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.small),
    fontWeight: typography.fontWeight.medium,
    lineHeight: lh.small,
    color: colors.text.primary,
  },
};

const createComponents = (mode: PaletteMode): ThemeOptions['components'] => {
  const isDark = mode === 'dark';
  void isDark;
  const dividerColor = colors.border.subtle;
  const appBarBg = colors.background.default;
  const appBarColor = colors.text.primary;
  const appBarBorder = colors.border.subtle;

  return {
    ...getInteractiveComponentOverrides(mode),
    MuiCssBaseline: {
      styleOverrides: {
        ':root': typeScaleCssVars,
        body: {
          backgroundColor: colors.background.default,
          color: colors.text.primary,
          fontFamily: typography.fontFamily,
          fontSize: px(fs.body),
          lineHeight: lh.body,
          fontWeight: typography.fontWeight.regular,
        },
      },
    },
    MuiAppBar: {
      defaultProps: { elevation: 0 },
      styleOverrides: {
        root: {
          backgroundColor: appBarBg,
          color: appBarColor,
          borderBottom: `1px solid ${appBarBorder}`,
          /** Esquina interior con el menú lateral del edificio (sin redondeo). */
          borderBottomLeftRadius: 0,
          minHeight: spacing.headerHeight,
          '& .MuiToolbar-root': {
            minHeight: spacing.headerHeight,
            paddingLeft: `${spacing.xl}px`,
            paddingRight: `${spacing.xl}px`,
          },
          '& .MuiTypography-root': { color: 'inherit' },
          '& .MuiIconButton-root': { color: 'inherit' },
          '& .MuiSvgIcon-root': { color: 'inherit' },
          '& .MuiTabs-root': { minHeight: spacing.headerHeight },
          '& .MuiTab-root': {
            color: colors.text.secondary,
            minHeight: spacing.headerHeight,
            '&.Mui-selected': { color: appBarColor },
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: isLightTheme ? control.radiusCard : radiusSm,
          boxShadow: cardShadow,
          border: `1px solid ${dividerColor}`,
          backgroundColor: colors.background.paper,
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: ({ ownerState, theme: muiTheme }) => {
          const multiline = Boolean(ownerState.multiline);
          const small = ownerState.size !== 'medium';
          const hasLabel = ownerState.label != null && ownerState.label !== '';
          return {
            ...(ownerState.fullWidth ? { width: '100%' } : {}),
            overflow: 'visible',
            ...(hasLabel ? getCorporateOutlinedNotchLegendSx() : {}),
            '& .MuiOutlinedInput-root': {
              ...(multiline ? multilineOutlinedInputSx(small) : {}),
              '&.Mui-disabled .MuiOutlinedInput-input': {
                color: colors.text.disabled,
                WebkitTextFillColor: colors.text.disabled,
              },
            },
            '& .MuiInputLabel-root': getCorporateOutlinedLabelSx(muiTheme),
          };
        },
      },
    },
    MuiTableBody: {
      styleOverrides: {
        root: {
          // Zebra/hover en celdas vía getCorporateTableDensitySx (evita bandas en filas de panel expandido).
        },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        root: {
          padding: table.cellPadding,
          fontSize: table.bodyFontSize,
          borderBottom: `1px solid ${dividerColor}`,
          color: table.bodyColor,
          boxSizing: 'border-box',
        },
        head: {
          fontWeight: typography.fontWeight.semibold,
          fontSize: table.headerFontSize,
          ...(isLightTheme ? monoLabelHeadSx : {}),
          backgroundColor: table.headerBackground,
          color: table.headerColor,
          borderBottom: table.headerBorderBottom,
          padding: table.cellPadding,
          boxSizing: 'border-box',
        },
      },
    },
    MuiAvatar: {
      styleOverrides: {
        root: {
          backgroundColor: colors.primary.main,
          color: colors.primary.contrastText,
          width: 32,
          height: 32,
          fontSize: px(fs.small),
          fontWeight: typography.fontWeight.semibold,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        // MUI oscurece con un degradado de «elevación»: aquí las superficies son planas.
        root: { borderRadius: radiusSm, backgroundImage: 'none' },
        outlined: {
          borderColor: colors.border.subtle,
          ...(isLightTheme
            ? {
                borderRadius: control.radiusCard,
                boxShadow: cardShadow,
                backgroundColor: colors.background.paper,
              }
            : {}),
        },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: colors.background.button,
          color: colors.text.primary,
          border: `1px solid ${colors.border.strong}`,
          fontSize: px(fs.small),
          lineHeight: lh.small,
          borderRadius: radiusSm,
        },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: {
          borderRadius: `${control.radiusDialog}px`,
          boxShadow: 'none',
          border: `1px solid ${colors.border.strong}`,
          backgroundColor: colors.background.paper,
          minWidth: 320,
        },
      },
    },
    MuiDialogTitle: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamilyDisplay,
          fontSize: px(fs.h3),
          fontWeight: typography.fontWeight.regular,
          lineHeight: lh.subheading,
          padding: `${spacing.xl}px ${spacing.xxl}px`,
          color: colors.text.primary,
        },
      },
    },
    MuiDialogContent: {
      styleOverrides: {
        root: {
          padding: `${spacing.xl}px ${spacing.xxl}px`,
          // MUI anula paddingTop tras DialogTitle; forzar 16px
          '.MuiDialogTitle-root + &': {
            paddingTop: `${spacing.xl}px`,
          },
        },
      },
    },
    MuiDialogActions: {
      styleOverrides: {
        root: ({ theme }) => ({
          padding: `${spacing.lg}px ${spacing.xxl}px`,
          gap: spacing.md,
          borderTop: `1px solid ${theme.palette.divider}`,
          backgroundColor: 'transparent',
        }),
      },
    },
    MuiDivider: {
      styleOverrides: {
        root: { borderColor: dividerColor },
      },
    },
    MuiLink: {
      styleOverrides: {
        root: {
          color: colors.link.main,
          textDecoration: 'none',
          fontWeight: typography.fontWeight.medium,
          fontSize: typography.fontSize.link,
          '&:hover': {
            color: colors.link.hover,
            textDecoration: 'underline',
          },
          '&:active': { color: colors.link.active },
        },
      },
    },
    ...getAlertComponentOverrides(),
    MuiSnackbar: {
      styleOverrides: {
        root: {
          '& .MuiSnackbarContent-root': { borderRadius: radiusSm },
        },
      },
    },
  };
};

const createThemeOptions = (mode: PaletteMode): ThemeOptions => {
  return {
    palette: {
      mode,
      primary: {
        main: colors.primary.main,
        light: colors.primary.light,
        dark: colors.primary.dark,
        contrastText: colors.primary.contrastText,
      },
      secondary: colors.accentSecondary,
      success: colors.success,
      warning: colors.warning,
      error: colors.error,
      info: colors.info,
      background: {
        default: colors.background.default,
        paper: colors.background.paper,
      },
      text: { primary: colors.text.primary, secondary: colors.text.secondary, disabled: colors.text.disabled },
      divider: colors.border.subtle,
      action: {
        hover: overlay(0.05),
        selected: overlay(0.08),
        focus: overlay(0.12),
      },
    },
    typography: {
      ...typographyConfig,
      htmlFontSize: 16,
    },
    spacing: 4,
    shape: { borderRadius: radiusSm },
    shadows: shadows as any,
    components: createComponents(mode),
    custom: {
      colors,
      gradients,
      logoPaths,
      shape,
      typography,
      mode,
    },
  };
};

/** Tema de la consola en el modo elegido (claro u oscuro; ver themeMode.ts). */
export const theme = createTheme(createThemeOptions(ACTIVE_THEME_MODE));
export const darkTheme = theme;
export type AppTheme = typeof theme;

const borderDivider = colors.border.subtle;

const typographyProfile: ThemeOptions['typography'] = {
  fontFamily: typography.fontFamily,
  fontSize: px(fs.body),
  h4: {
    fontFamily: typography.fontFamilyDisplay,
    fontSize: px(fs.h4),
    fontWeight: typography.fontWeight.semibold,
    lineHeight: lh.subheading,
    color: colors.text.primary,
  },
  h6: {
    fontFamily: typography.fontFamilyDisplay,
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.medium,
    lineHeight: lh.body,
    color: colors.text.primary,
  },
  body1: {
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.regular,
    lineHeight: lh.body,
    color: colors.text.primary,
  },
  body2: {
    fontSize: px(fs.small),
    fontWeight: typography.fontWeight.regular,
    lineHeight: lh.small,
    color: colors.text.secondary,
  },
  caption: {
    fontSize: px(fs.caption),
    fontWeight: typography.fontWeight.regular,
    lineHeight: lh.small,
    color: colors.text.hint,
  },
  button: {
    fontFamily: typography.fontFamily,
    textTransform: 'none',
    fontWeight: typography.fontWeight.medium,
    fontSize: px(fs.body),
    lineHeight: lh.tight,
  },
};

export const profileTheme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: colors.primary.main,
      light: colors.primary.light,
      dark: colors.primary.dark,
      contrastText: colors.primary.contrastText,
    },
    secondary: {
      main: colors.accentSecondary.main,
      light: colors.accentSecondary.light,
      dark: colors.accentSecondary.dark,
      contrastText: colors.accentSecondary.contrastText,
    },
    success: colors.success,
    warning: colors.warning,
    error: colors.error,
    info: colors.info,
    background: {
      default: colors.background.secondary,
      paper: colors.background.paper,
    },
    text: {
      primary: colors.text.primary,
      secondary: colors.text.secondary,
      disabled: colors.text.disabled,
    },
    divider: borderDivider,
  },
  typography: {
    ...typographyConfig,
    ...typographyProfile,
    htmlFontSize: 16,
  },
  shape: { borderRadius: radiusSm },
  shadows: shadows as any,
  components: {
    ...getInteractiveComponentOverrides('light'),
    MuiPaper: {
      styleOverrides: {
        root: {
          boxShadow: shadows[1],
          border: `1px solid ${borderDivider}`,
          borderRadius: shape.borderRadius.large,
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          boxShadow: shadows[1],
          border: '1px solid',
          borderColor: borderDivider,
          borderRadius: radiusSm,
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-root': {
            backgroundColor: colors.background.paper,
          },
        },
      },
    },
    MuiAvatar: {
      styleOverrides: { root: { backgroundColor: colors.primary.main } },
    },
  },
});
