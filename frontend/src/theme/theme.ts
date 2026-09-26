/**
 * Tema corporativo — Identidad visual Kiril / Aliseda
 */

import { createTheme, ThemeOptions } from '@mui/material/styles';
import { colors, typography, shape, shadows, gradients, logoPaths, spacing, fontSizePx, control, table, page, typeScaleCssVars } from './designTokens';
import {
  getInteractiveComponentOverrides,
  getCorporateOutlinedLabelSx,
  getCorporateOutlinedNotchLegendSx,
  multilineOutlinedInputSx,
} from './interactiveControls';
import { getAlertComponentOverrides } from './alertStyles';

type PaletteMode = 'light' | 'dark';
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
    fontWeight: typography.fontWeight.bold,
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
    fontFamily: typography.fontFamily,
    textTransform: 'none',
    fontWeight: typography.fontWeight.semibold,
    fontSize: px(fs.body),
    lineHeight: lh.tight,
  },
  caption: {
    fontSize: px(fs.caption),
    lineHeight: lh.small,
    color: colors.text.secondary,
  },
  overline: {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.eyebrow),
    fontWeight: typography.fontWeight.bold,
    letterSpacing: page.eyebrowLetterSpacing,
    lineHeight: lh.tight,
    textTransform: 'uppercase',
    color: colors.primary.main,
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
  const dividerColor = isDark ? 'rgba(255,255,255,0.12)' : colors.border.subtle;
  const appBarBg = colors.primary.main;
  const appBarColor = colors.primary.contrastText;
  const appBarBorder = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.15)';

  return {
    ...getInteractiveComponentOverrides(mode),
    MuiCssBaseline: {
      styleOverrides: {
        ':root': typeScaleCssVars,
        body: {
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
            color: 'rgba(255,255,255,0.72)',
            minHeight: spacing.headerHeight,
            '&.Mui-selected': { color: appBarColor },
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: radiusSm,
          boxShadow: shadows[1],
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
          color: '#FFFFFF',
          width: 32,
          height: 32,
          fontSize: px(fs.small),
          fontWeight: typography.fontWeight.semibold,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: { borderRadius: radiusSm },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: colors.background.dark,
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
          boxShadow: shadows[3],
          minWidth: 320,
        },
      },
    },
    MuiDialogTitle: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamilyDisplay,
          fontSize: px(fs.h3),
          fontWeight: typography.fontWeight.bold,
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
          backgroundColor: colors.neutral.light,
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
        contrastText: '#FFFFFF',
      },
      secondary: colors.accentSecondary,
      success: colors.success,
      warning: colors.warning,
      error: colors.error,
      info: colors.info,
      background: {
        default: mode === 'dark' ? colors.background.dark : colors.background.default,
        paper: mode === 'dark' ? '#2a2a2a' : '#FFFFFF',
      },
      text: mode === 'dark'
        ? { primary: '#FFFFFF', secondary: 'rgba(255,255,255,0.72)', disabled: colors.text.disabled }
        : colors.text,
      divider: mode === 'dark' ? 'rgba(255, 255, 255, 0.12)' : colors.border.subtle,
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

export const theme = createTheme(createThemeOptions('light'));
export const darkTheme = createTheme(createThemeOptions('dark'));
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
