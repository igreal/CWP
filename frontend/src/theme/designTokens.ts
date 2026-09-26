/**
 * Design Tokens — Identidad visual Aliseda Inmobiliaria (Brickee DS)
 * Fuente: Manual de identidad visual corporativa Aliseda v1.2 · junio 2026
 */

import {
  typeLineHeight,
  typeScale,
  typeScaleCss,
} from './typographyScale';

export {
  snapToTypeScale,
  typeLineHeight,
  typeRole,
  typeScale,
  typeScaleCss,
  typeScaleCssVars,
  typeScalePx,
  TYPE_SCALE_STEPS,
} from './typographyScale';
export type { TypeScaleToken } from './typographyScale';

export const colors = {
  /** Naranja institucional — CTAs, enlaces, acentos, punto del logotipo */
  primary: {
    main: '#E58C00',
    light: '#F37520',
    dark: '#B86F00',
    contrastText: '#FFFFFF',
  },

  logo: {
    main: '#20242D',
    light: '#FFF5E5',
    dark: '#15181E',
    contrastText: '#FFFFFF',
    dot: '#E58C00',
    onPrimary: '#FFF5E5',
    onAccent: '#FFFFFF',
  },

  accent: {
    main: '#E58C00',
    light: '#F37520',
    dark: '#B86F00',
    contrastText: '#FFFFFF',
  },

  accentSecondary: {
    main: '#5F6C87',
    light: '#7886A0',
    dark: '#4A5469',
    contrastText: '#FFFFFF',
  },

  ink: {
    main: '#20242D',
    soft: '#353C4B',
  },

  text: {
    primary: '#20242D',
    secondary: 'rgba(32, 36, 45, 0.72)',
    disabled: '#96A1B5',
    hint: 'rgba(32, 36, 45, 0.5)',
    helper: 'rgba(32, 36, 45, 0.72)',
    tertiary: '#96A1B5',
  },

  icon: {
    default: '#20242D',
    highlighted: '#E58C00',
    disabled: '#96A1B5',
  },

  tab: {
    default: 'rgba(32, 36, 45, 0.72)',
    selected: '#E58C00',
    disabled: '#96A1B5',
  },

  link: {
    main: '#E58C00',
    hover: '#F37520',
    active: '#B86F00',
  },

  border: {
    subtle: '#E1E4EA',
    strong: '#CBCBCB',
  },

  background: {
    default: '#FFFFFF',
    paper: '#FFFFFF',
    secondary: '#FFF8F1',
    elevated: '#FFFFFF',
    dark: '#20242D',
    button: '#EBEBEB',
    crema: '#FFF8F1',
    cremaHover: '#FFEBCC',
  },

  neutral: {
    main: '#E1E4EA',
    light: '#FFF8F1',
    dark: '#CBCBCB',
  },

  slate: {
    main: '#5F6C87',
    dark: '#4A5469',
  },

  success: {
    main: '#428542',
    light: '#E8F5E8',
    dark: '#2E5E2E',
    contrastText: '#FFFFFF',
  },
  warning: {
    main: '#B45309',
    light: '#FEF8F4',
    dark: '#92400E',
    contrastText: '#FFFFFF',
  },
  error: {
    main: '#C62828',
    light: '#FDE8EC',
    dark: '#8E0000',
    contrastText: '#FFFFFF',
  },
  info: {
    main: '#24B4E0',
    light: '#E8F7FC',
    dark: '#017194',
    contrastText: '#FFFFFF',
  },

  highlight: {
    yellow: '#FFE153',
    blue: '#24B4E0',
    purple: '#503ABF',
  },

  chartPalette: [
    '#E58C00', '#20242D', '#5F6C87', '#24B4E0', '#428542',
    '#FFE153', '#503ABF', '#96A1B5', '#FFF8F1', '#15181E',
  ] as const,

  badge: {
    success: { main: '#428542', light: '#E8F5E8', dark: '#2E5E2E', contrastText: '#ffffff', vibrant: '#428542' },
    error: { main: '#C62828', light: '#FDE8EC', dark: '#8E0000', contrastText: '#ffffff', vibrant: '#C62828' },
    warning: { main: '#B45309', light: '#FEF8F4', dark: '#92400E', contrastText: '#ffffff', vibrant: '#B45309' },
    info: { main: '#24B4E0', light: '#E8F7FC', dark: '#017194', contrastText: '#ffffff', vibrant: '#24B4E0' },
    accent: { main: '#E58C00', light: 'rgba(229, 140, 0, 0.08)', dark: '#B86F00', contrastText: '#ffffff', vibrant: '#E58C00' },
    accentSecondary: { main: '#5F6C87', light: '#F0F2F5', dark: '#4A5469', contrastText: '#ffffff', vibrant: '#5F6C87' },
    neutral: { main: '#96A1B5', light: '#FFF8F1', dark: '#20242D', contrastText: '#20242D', subtle: '#FFF8F1' },
  },

  /** Chrome de navegación — sidebar crema Brickee DS */
  sidebar: {
    bg: '#FFF8F1',
    border: '#E1E4EA',
    text: '#20242D',
    textMuted: '#5F6C87',
    textDisabled: '#96A1B5',
    activeBg: 'rgba(229, 140, 0, 0.08)',
    activeAccent: '#E58C00',
    hoverBg: 'rgba(229, 140, 0, 0.05)',
  },
};

export const typography = {
  /** Roboto — componentes Material (manual §5.3) */
  fontFamily: '"Roboto", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
  /** ES Rebond Grotesque — UI e interfaz (fallback: Plus Jakarta Sans) */
  fontFamilyDisplay: '"Plus Jakarta Sans", "ES Rebond Grotesque", Arial, sans-serif',
  /** New Spirit — display hero (fallback: Fraunces) */
  fontFamilyHighlight: '"Fraunces", "New Spirit", Georgia, serif',
  fontWeight: { regular: 400, medium: 500, semibold: 600, bold: 700, black: 800 },
  fontSize: {
    display: typeScaleCss('display'),
    h1: typeScaleCss('heading'),
    h2: typeScaleCss('page'),
    h3: typeScaleCss('title'),
    h4: typeScaleCss('subtitle'),
    h5: typeScaleCss('body'),
    body: typeScaleCss('body'),
    small: typeScaleCss('caption'),
    link: typeScaleCss('body'),
    caption: typeScaleCss('caption'),
    eyebrow: typeScaleCss('micro'),
    micro: typeScaleCss('micro'),
    subtitle: typeScaleCss('subtitle'),
    title: typeScaleCss('title'),
    page: typeScaleCss('page'),
    heading: typeScaleCss('heading'),
  },
  lineHeight: {
    display: typeLineHeight.display,
    heading: typeLineHeight.heading,
    page: typeLineHeight.page,
    subheading: typeLineHeight.title,
    section: typeLineHeight.subtitle,
    body: typeLineHeight.body,
    small: typeLineHeight.caption,
    tight: typeLineHeight.tight,
    micro: typeLineHeight.micro,
  },
} as const;

export const fontSizePx = (token: string) => parseFloat(token);

export const spacing = {
  unit: 4,
  xs: 2,
  sm: 4,
  md: 8,
  lg: 12,
  xl: 16,
  xxl: 24,
  xxxl: 32,
  headerHeight: 72,
  sidebarWidth: 280,
};

export const page = {
  titleFontWeight: typography.fontWeight.bold,
  titleLetterSpacing: '-0.02em',
  eyebrowLetterSpacing: '0.12em',
  blockGap: 2,
} as const;

export const kpi = {
  valueFontWeight: typography.fontWeight.black,
  labelFontWeight: typography.fontWeight.regular,
  valueFontSize: typography.fontSize.h4,
  gridSpacing: 1,
  gridSpacingCard: 1.5,
  cellCardPadding: 2,
  cellPadding: 1,
  labelMarginTop: 0.5,
  extraMarginTop: 0.5,
  inlineSpacing: 2.5,
  footnotesMarginTop: 1,
  blockMarginTop: 2,
  inlinePanelPaddingX: 2,
  inlinePanelPaddingY: 1.25,
} as const;

export const chart = {
  tick: typeScale.micro,
  legend: typeScale.caption,
  axisLabel: typeScale.caption,
  tooltip: typeScale.body,
  legendIconSize: 10,
} as const;

export const shape = {
  borderRadius: { none: 0, small: 8, medium: 12, large: 16, xlarge: 24, round: '50%', button: 4.8 },
  borderWidth: { thin: 1, medium: 1, thick: 2 },
};

export const callout = {
  padding: '12px 14px',
  borderWidth: 4,
  radius: shape.borderRadius.medium,
  brand: {
    border: colors.primary.main,
    background: 'rgba(229, 140, 0, 0.08)',
  },
  info: {
    border: colors.info.main,
    background: colors.info.light,
  },
  warning: {
    border: colors.warning.main,
    background: colors.warning.light,
  },
} as const;

export const table = {
  rowHeight: 48,
  rowHeightSmall: 36,
  headerRowHeight: 48,
  headerRowHeightSmall: 36,
  cellPadding: '10px 14px',
  cellPaddingSmall: '6px 10px',
  /** Gris neutro — mejor contraste con texto naranja que el fondo crema corporativo */
  headerBackground: '#F5F5F5',
  headerColor: colors.primary.dark,
  headerFontSize: typeScaleCss('caption'),
  headerFontSizeSmall: typeScaleCss('micro'),
  headerBorderBottom: `2px solid ${colors.border.strong}`,
  bodyFontSize: typography.fontSize.small,
  bodyFontSizeSmall: typography.fontSize.small,
  bodyColor: colors.text.primary,
  bodyColorSecondary: colors.text.secondary,
  metaFontSize: typeScaleCss('caption'),
  metaFontSizeSmall: typeScaleCss('micro'),
  chipHeight: 20,
  chipHeightSmall: 18,
  chipFontSize: typeScaleCss('caption'),
  chipFontSizeSmall: typeScaleCss('micro'),
  bodyRowBackground: colors.background.paper,
  zebraRowBackground: '#FAFAFA',
} as const;

export const control = {
  height: 36,
  heightDense: 32,
  heightLarge: 40,
  radius: 8,
  radiusPanel: 8,
  radiusDialog: 12,
  radiusCard: 16,
  radiusButton: 4.8,
  paddingX: 12,
  paddingXButton: 16,
  paddingY: 6,
  fontSize: typeScale.caption,
  fontSizeDense: typeScale.caption,
  labelFontSize: typography.fontSize.body,
  fontWeight: 600,
  fontWeightControl: 400,
  iconSize: 20,
  iconSizeDense: 18,
  switchWidth: 36,
  switchHeight: 20,
  switchThumb: 14,
  switchPadding: 3,
} as const;

export const chip = {
  borderRadius: 12,
  borderRadiusInteractive: control.radius,
  height: table.chipHeight,
  heightSmall: table.chipHeightSmall,
  heightInteractive: control.heightDense,
  fontSize: table.chipFontSize,
  fontSizeSmall: table.chipFontSizeSmall,
  fontWeight: typography.fontWeight.medium,
  textTransform: 'none' as const,
  letterSpacing: 'normal',
  labelPaddingX: 10,
  labelPaddingXSmall: 8,
  labelPaddingY: 0,
  labelPaddingXInteractive: control.paddingX,
  labelPaddingYInteractive: 4,
} as const;

export const dialog = {
  sectionTitleSize: typography.fontSize.body,
  sectionTitleFontWeight: typography.fontWeight.semibold,
  sectionSubtitleSize: typography.fontSize.small,
  sectionGapPx: spacing.xxl,
  sectionHeaderBottomPx: spacing.xl,
  fieldGapPx: spacing.xl,
  gridSpacing: spacing.xl / spacing.unit,
} as const;

export const shadows = [
  'none',
  '0 4px 16px rgba(229, 140, 0, 0.08)',
  '0 12px 32px rgba(32, 36, 45, 0.10)',
  '0 16px 40px rgba(32, 36, 45, 0.12)',
  '0 24px 48px rgba(32, 36, 45, 0.16)',
  ...Array(20).fill('none'),
] as any;

export const gradients = {
  primary: 'linear-gradient(135deg, #15181E 0%, #20242D 55%, #E58C00 100%)',
  primaryReverse: 'linear-gradient(135deg, #E58C00 0%, #20242D 45%, #15181E 100%)',
  ink: 'linear-gradient(135deg, #15181E 0%, #20242D 100%)',
  accent: 'linear-gradient(135deg, #B86F00 0%, #E58C00 100%)',
  accentSecondary: 'linear-gradient(135deg, #4A5469 0%, #5F6C87 100%)',
  logo: 'none',
  logoToPrimary: 'none',
  hero: 'linear-gradient(135deg, #15181E 0%, #20242D 55%, #E58C00 100%)',
  heroOverlay: 'linear-gradient(135deg, rgba(21, 24, 30, 0.88) 0%, rgba(32, 36, 45, 0.72) 45%, rgba(229, 140, 0, 0.35) 100%)',
  overlay: 'rgba(0, 0, 0, 0.32)',
  overlayLight: 'rgba(255, 255, 255, 0.92)',
};

export const authBackgroundGradients: Record<string, string> = {
  '1': gradients.hero,
  '2': gradients.ink,
  '3': gradients.primary,
};

export const breakpoints = { xs: 0, sm: 600, md: 960, lg: 1280, xl: 1920 };

export const zIndex = {
  base: 0,
  dropdown: 1000,
  sticky: 1020,
  fixed: 1030,
  modalBackdrop: 1040,
  modal: 1050,
  popover: 1060,
  tooltip: 1070,
  appBar: 1100,
  drawer: 1200,
  snackbar: 1400,
};

export const transitions = {
  duration: {
    shortest: 50,
    shorter: 100,
    short: 150,
    standard: 200,
    complex: 300,
    enteringScreen: 200,
    leavingScreen: 150,
  },
  easing: {
    easeInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
    easeOut: 'cubic-bezier(0.0, 0, 0.2, 1)',
    easeIn: 'cubic-bezier(0.4, 0, 1, 1)',
    sharp: 'cubic-bezier(0.4, 0, 0.6, 1)',
  },
};

export const logoPaths = {
  horizontal: '/assets/logos/logo-aliseda-default.svg',
  horizontalOnPrimary: '/assets/logos/logo-aliseda-light.svg',
  light: '/assets/logos/logo-aliseda-light.svg',
  dark: '/assets/logos/logo-aliseda-default.svg',
  lightPng: '/assets/logos/logo-aliseda-default.svg',
  darkPng: '/assets/logos/logo-aliseda-default.svg',
  watermark: '/assets/logos/logo-watermark.svg',
  favicon: '/assets/logos/favicon.ico',
  mobile: '/assets/logos/logo-aliseda-default.svg',
  mobileOnPrimary: '/assets/logos/logo-aliseda-light.svg',
  vertical: '/assets/logos/logo-aliseda-default.svg',
};

export const brandAssets = {
  loginHero: '/assets/images/aliseda-login-hero.jpg',
  productName: 'Kiril',
  companyName: 'Aliseda Inmobiliaria',
};

export type ThemeMode = 'light' | 'dark';

export function getThemeColors(mode: ThemeMode) {
  const isDark = mode === 'dark';
  return {
    background: {
      default: isDark ? colors.background.dark : colors.background.default,
      paper: isDark ? colors.background.dark : colors.background.paper,
      secondary: isDark ? colors.ink.soft : colors.background.secondary,
      alternate: isDark ? colors.background.dark : colors.background.secondary,
      hover: colors.background.button,
      dark: colors.background.dark,
    },
    text: {
      primary: isDark ? '#F5F8FB' : colors.text.primary,
      secondary: isDark ? 'rgba(255, 255, 255, 0.72)' : colors.text.secondary,
      hint: isDark ? 'rgba(255, 255, 255, 0.5)' : colors.text.hint,
      disabled: colors.text.disabled,
      helper: isDark ? 'rgba(255, 255, 255, 0.72)' : colors.text.helper,
    },
  };
}

export const CHART_PALETTE = colors.chartPalette;

/** Compatibilidad legacy */
export const kirilTokens = {
  blue: colors.ink.main,
  teal: colors.primary.main,
  violet: colors.highlight.purple,
  slate: colors.text.primary,
  cloud: colors.background.secondary,
  gray: colors.border.subtle,
  sideBg: colors.sidebar.bg,
  sideBorder: colors.sidebar.border,
  fontFamily: typography.fontFamily,
  displayFamily: typography.fontFamilyDisplay,
};

export default { colors, typography, spacing, shape, shadows, gradients, breakpoints, zIndex, transitions, logoPaths, authBackgroundGradients, CHART_PALETTE, brandAssets };
