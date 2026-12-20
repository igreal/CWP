/**
 * Design Tokens — CWP · Cognition Workers Platform
 * Línea «Instrumento»: negro OLED, tipografía como jerarquía (Space Grotesk / Space Mono,
 * Doto para momentos hero), color solo para estado y el rojo como única interrupción.
 */

import { alpha } from '@mui/material/styles';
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
import { ACTIVE_THEME_MODE, type ThemeMode } from './themeMode';
export { ACTIVE_THEME_MODE } from './themeMode';

const darkColors = {
  /** Acción principal: blanco sobre negro (botones pill, foco). */
  primary: {
    main: '#FFFFFF',
    light: '#FFFFFF',
    dark: '#D6D6D6',
    contrastText: '#000000',
  },

  logo: {
    main: '#FFFFFF',
    light: '#FFFFFF',
    dark: '#000000',
    contrastText: '#000000',
    /** El punto rojo: la única interrupción de la marca. */
    dot: '#D71921',
    onPrimary: '#000000',
    onAccent: '#FFFFFF',
  },

  accent: {
    main: '#D71921',
    light: '#FF5A5F',
    dark: '#A8131A',
    contrastText: '#FFFFFF',
  },

  accentSecondary: {
    main: '#9A9A9A',
    light: '#B8B8B8',
    dark: '#6E6E6E',
    contrastText: '#000000',
  },

  ink: {
    main: '#FFFFFF',
    soft: '#B8B8B8',
  },

  text: {
    primary: '#E8E8E8',
    secondary: '#9A9A9A',
    disabled: '#6E6E6E',
    hint: '#6E6E6E',
    helper: '#9A9A9A',
    tertiary: '#6E6E6E',
  },

  icon: {
    default: '#E8E8E8',
    highlighted: '#FFFFFF',
    disabled: '#6E6E6E',
  },

  tab: {
    default: '#9A9A9A',
    selected: '#FFFFFF',
    disabled: '#6E6E6E',
  },

  link: {
    main: '#E8E8E8',
    hover: '#FFFFFF',
    active: '#D6D6D6',
  },

  border: {
    subtle: '#1F1F1F',
    strong: '#3A3A3A',
  },

  background: {
    default: '#000000',
    paper: '#0B0B0B',
    secondary: '#111111',
    elevated: '#111111',
    dark: '#000000',
    button: '#1A1A1A',
    crema: '#111111',
    cremaHover: '#1A1A1A',
  },

  neutral: {
    main: '#262626',
    light: '#0B0B0B',
    dark: '#3A3A3A',
  },

  slate: {
    main: '#9A9A9A',
    dark: '#6E6E6E',
  },

  success: {
    main: '#4FBF72',
    light: 'rgba(79, 191, 114, 0.12)',
    dark: '#3A9A58',
    contrastText: '#000000',
  },
  warning: {
    main: '#E3A93B',
    light: 'rgba(227, 169, 59, 0.12)',
    dark: '#B8842A',
    contrastText: '#000000',
  },
  error: {
    main: '#FF5A5F',
    light: 'rgba(215, 25, 33, 0.14)',
    dark: '#D71921',
    contrastText: '#FFFFFF',
  },
  info: {
    main: '#8FB3E0',
    light: 'rgba(143, 179, 224, 0.12)',
    dark: '#6A8FBF',
    contrastText: '#000000',
  },

  highlight: {
    yellow: '#E3A93B',
    blue: '#8FB3E0',
    purple: '#B8B8B8',
  },

  /** Datos: primero opacidad (blanco 100/60/30), después color de estado. */
  chartPalette: [
    '#FFFFFF', 'rgba(255,255,255,0.6)', 'rgba(255,255,255,0.3)', '#4FBF72', '#E3A93B',
    '#FF5A5F', '#8FB3E0', '#9A9A9A', '#3A3A3A', '#6E6E6E',
  ] as string[],

  badge: {
    success: { main: '#4FBF72', light: 'rgba(79, 191, 114, 0.12)', dark: '#4FBF72', contrastText: '#000000', vibrant: '#4FBF72' },
    error: { main: '#FF5A5F', light: 'rgba(215, 25, 33, 0.14)', dark: '#FF5A5F', contrastText: '#FFFFFF', vibrant: '#D71921' },
    warning: { main: '#E3A93B', light: 'rgba(227, 169, 59, 0.12)', dark: '#E3A93B', contrastText: '#000000', vibrant: '#E3A93B' },
    info: { main: '#8FB3E0', light: 'rgba(143, 179, 224, 0.12)', dark: '#8FB3E0', contrastText: '#000000', vibrant: '#8FB3E0' },
    accent: { main: 'var(--cwp-accent, #FFFFFF)', light: 'rgba(255, 255, 255, 0.08)', dark: '#FFFFFF', contrastText: '#000000', vibrant: 'var(--cwp-accent, #FFFFFF)' },
    accentSecondary: { main: '#9A9A9A', light: 'rgba(255, 255, 255, 0.06)', dark: '#B8B8B8', contrastText: '#000000', vibrant: '#9A9A9A' },
    neutral: { main: '#9A9A9A', light: '#111111', dark: '#E8E8E8', contrastText: '#E8E8E8', subtle: '#111111' },
  },

  /** Chrome de navegación — negro OLED, texto como jerarquía. */
  sidebar: {
    bg: '#000000',
    border: '#1F1F1F',
    text: '#FFFFFF',
    textMuted: '#9A9A9A',
    textDisabled: '#6E6E6E',
    activeBg: 'transparent',
    activeAccent: 'var(--cwp-accent, #FFFFFF)',
    hoverBg: 'rgba(255, 255, 255, 0.04)',
  },
};

type Palette = typeof darkColors;

/**
 * Versión clara: gris-blanco cálido + tarjetas blancas suaves + tinta; el lima es la única
 * interrupción (acento, «ahora», «te espera»). `--cwp-accent` sigue siendo el override de marca.
 */
const lightColors: Palette = {
  primary: { main: '#1C1A17', light: '#3A362F', dark: '#000000', contrastText: '#FFFFFF' },
  logo: {
    main: '#1C1A17', light: '#3A362F', dark: '#000000', contrastText: '#FFFFFF',
    dot: 'var(--cwp-accent, #D8F34E)', onPrimary: '#FFFFFF', onAccent: '#1C1A17',
  },
  accent: { main: 'var(--cwp-accent, #D8F34E)', light: '#E8F99A', dark: '#B4CC2C', contrastText: '#1C1A17' },
  accentSecondary: { main: '#315E81', light: '#4A7BA6', dark: '#24465F', contrastText: '#FFFFFF' },
  ink: { main: '#1C1A17', soft: '#5B564E' },
  text: {
    primary: '#1C1A17', secondary: '#5B564E', disabled: '#9A9489', hint: '#9A9489', helper: '#5B564E',
    tertiary: '#9A9489',
  },
  icon: { default: '#5B564E', highlighted: '#1C1A17', disabled: '#9A9489' },
  tab: { default: '#5B564E', selected: '#1C1A17', disabled: '#9A9489' },
  link: { main: '#1C1A17', hover: '#000000', active: '#5B564E' },
  border: { subtle: '#ECEAE5', strong: '#E0DDD6' },
  background: {
    default: '#F1F0ED', paper: '#FFFFFF', secondary: '#F7F6F3', elevated: '#FFFFFF', dark: '#E9E7E2',
    button: '#ECEAE5', crema: '#F7F6F3', cremaHover: '#ECEAE5',
  },
  neutral: { main: '#E0DDD6', light: '#F7F6F3', dark: '#CFCBC2' },
  slate: { main: '#5B564E', dark: '#3A362F' },
  success: { main: '#2F8F5B', light: 'rgba(47, 143, 91, 0.12)', dark: '#237046', contrastText: '#FFFFFF' },
  warning: { main: '#B97B0F', light: 'rgba(185, 123, 15, 0.14)', dark: '#8F5E0B', contrastText: '#FFFFFF' },
  error: { main: '#C04A3E', light: 'rgba(192, 74, 62, 0.10)', dark: '#9A3A30', contrastText: '#FFFFFF' },
  info: { main: '#315E81', light: 'rgba(49, 94, 129, 0.12)', dark: '#24465F', contrastText: '#FFFFFF' },
  highlight: { yellow: '#B97B0F', blue: '#315E81', purple: '#5B564E' },
  /** Datos: tinta 100/55/30, después el lima (primer color de estado) y los semánticos. */
  chartPalette: [
    '#1C1A17', 'rgba(28,26,23,0.55)', 'rgba(28,26,23,0.3)', '#D8F34E', '#2F8F5B',
    '#B97B0F', '#C04A3E', '#315E81', 'rgba(28,26,23,0.15)', '#9A9489',
  ],
  badge: {
    success: { main: '#2F8F5B', light: 'rgba(47, 143, 91, 0.12)', dark: '#2F8F5B', contrastText: '#FFFFFF', vibrant: '#2F8F5B' },
    error: { main: '#C04A3E', light: 'rgba(192, 74, 62, 0.10)', dark: '#C04A3E', contrastText: '#FFFFFF', vibrant: '#C04A3E' },
    warning: { main: '#B97B0F', light: 'rgba(185, 123, 15, 0.14)', dark: '#B97B0F', contrastText: '#FFFFFF', vibrant: '#B97B0F' },
    info: { main: '#315E81', light: 'rgba(49, 94, 129, 0.12)', dark: '#315E81', contrastText: '#FFFFFF', vibrant: '#315E81' },
    accent: { main: 'var(--cwp-accent, #D8F34E)', light: 'rgba(216, 243, 78, 0.28)', dark: '#4E5A0C', contrastText: '#1C1A17', vibrant: 'var(--cwp-accent, #D8F34E)' },
    accentSecondary: { main: '#315E81', light: 'rgba(49, 94, 129, 0.10)', dark: '#24465F', contrastText: '#FFFFFF', vibrant: '#315E81' },
    neutral: { main: '#5B564E', light: '#ECEAE5', dark: '#1C1A17', contrastText: '#1C1A17', subtle: '#ECEAE5' },
  },
  sidebar: {
    bg: '#FFFFFF',
    border: '#E0DDD6',
    text: '#1C1A17',
    textMuted: '#5B564E',
    textDisabled: '#9A9489',
    activeBg: 'transparent',
    activeAccent: 'var(--cwp-accent, #D8F34E)',
    hoverBg: 'rgba(216, 243, 78, 0.16)',
  },
};

export const colors: Palette = ACTIVE_THEME_MODE === 'light' ? lightColors : darkColors;
export const isLightTheme = ACTIVE_THEME_MODE === 'light';
/** Superposición translúcida sobre el fondo (hover, filas cambiadas, retícula). */
export const overlay = (opacity: number) =>
  isLightTheme ? `rgba(0, 0, 0, ${opacity})` : `rgba(255, 255, 255, ${opacity})`;

/**
 * alpha() que admite variables CSS: MUI `alpha()` solo acepta colores literales y
 * rompe con `var(--cwp-accent, …)` (color de marca dinámico). Con var() usa color-mix.
 */
export const alphaColor = (color: string, opacity: number): string =>
  color.includes('var(')
    ? `color-mix(in srgb, ${color} ${Math.round(opacity * 100)}%, transparent)`
    : alpha(color, opacity);

export const typography = {
  /** Space Grotesk — cuerpo e interfaz */
  fontFamily: '"Space Grotesk", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
  /** Space Grotesk — títulos */
  fontFamilyDisplay: '"Space Grotesk", -apple-system, BlinkMacSystemFont, sans-serif',
  /** Doto — matriz de puntos, solo para cifras hero y la marca */
  fontFamilyHighlight: '"Doto", "Space Mono", monospace',
  /** Space Mono — etiquetas, metadatos, cifras */
  fontFamilyMono: '"Space Mono", ui-monospace, "SFMono-Regular", Menlo, monospace',
  /** Disciplina Nothing: solo Regular y Medium (lo «bold» se expresa con tamaño y espacio). */
  fontWeight: { regular: 400, medium: 500, semibold: 500, bold: 500, black: 500 },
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
  headerHeight: 64,
  sidebarWidth: 232,
};

export const page = {
  titleFontWeight: typography.fontWeight.regular,
  titleLetterSpacing: '-0.02em',
  eyebrowLetterSpacing: '0.1em',
  blockGap: 2,
} as const;

export const kpi = {
  valueFontWeight: typography.fontWeight.regular,
  labelFontWeight: typography.fontWeight.regular,
  valueFontSize: typography.fontSize.h4,
  gridSpacing: 1,
  gridSpacingCard: 1.5,
  cellCardPadding: 4,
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
  borderRadius: { none: 0, small: 8, medium: 12, large: 16, xlarge: 16, round: '50%', button: 999 },
  borderWidth: { thin: 1, medium: 1, thick: 2 },
};

export const callout = {
  padding: '12px 14px',
  borderWidth: 4,
  radius: shape.borderRadius.medium,
  brand: {
    border: colors.border.strong,
    background: colors.background.paper,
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
  /** Cabecera: etiqueta monoespaciada gris sobre negro */
  headerBackground: colors.background.default,
  headerColor: colors.text.disabled,
  headerFontSize: typeScaleCss('caption'),
  headerFontSizeSmall: typeScaleCss('micro'),
  headerBorderBottom: `1px solid ${colors.border.strong}`,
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
  /** Sin cebra: filas idénticas, separadas por línea */
  zebraRowBackground: colors.background.paper,
} as const;

export const control = {
  height: 36,
  heightDense: 32,
  heightLarge: 40,
  radius: 8,
  radiusPanel: 8,
  radiusDialog: 12,
  radiusCard: 20,
  radiusButton: 999,
  paddingX: 12,
  paddingXButton: 16,
  paddingY: 6,
  fontSize: typeScale.caption,
  fontSizeDense: typeScale.caption,
  labelFontSize: typography.fontSize.body,
  fontWeight: 500,
  fontWeightControl: 400,
  iconSize: 20,
  iconSizeDense: 18,
  switchWidth: 36,
  switchHeight: 20,
  switchThumb: 14,
  switchPadding: 3,
} as const;

export const chip = {
  borderRadius: 999,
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

/** Sin sombras de MUI: superficies planas separadas por borde (menús y diálogos incluidos). */
export const shadows = Array(25).fill('none') as any;

/**
 * Elevación de tarjeta: solo en modo claro (tarjetas blancas «soft» sobre gris-blanco).
 * En oscuro las superficies siguen planas.
 */
export const cardShadow = isLightTheme
  ? '0 1px 2px rgba(28,26,23,0.05), 0 8px 24px rgba(28,26,23,0.06)'
  : 'none';
export const cardShadowHover = isLightTheme
  ? '0 1px 2px rgba(28,26,23,0.06), 0 12px 32px rgba(28,26,23,0.09)'
  : 'none';

/** Sin degradados: se conservan las claves como planos para compatibilidad. */
export const gradients = {
  primary: colors.background.default,
  primaryReverse: colors.background.default,
  ink: colors.background.default,
  accent: '#D71921',
  accentSecondary: colors.background.secondary,
  logo: 'none',
  logoToPrimary: 'none',
  hero: colors.background.default,
  heroOverlay: isLightTheme ? 'rgba(241, 240, 237, 0.6)' : 'rgba(0, 0, 0, 0.6)',
  overlay: isLightTheme ? 'rgba(0, 0, 0, 0.32)' : 'rgba(0, 0, 0, 0.72)',
  overlayLight: isLightTheme ? 'rgba(241, 240, 237, 0.92)' : 'rgba(0, 0, 0, 0.92)',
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
    /** Salida generosa estilo opencode: rápida al inicio, asentamiento largo. */
    expo: 'cubic-bezier(0.16, 1, 0.3, 1)',
  },
};

/**
 * Capa «fx» del rediseño: texturas de retícula, halos y presets de movimiento.
 * Todas las animaciones respetan prefers-reduced-motion (ver index.css).
 */
export const fx = {
  ease: transitions.easing.expo,
  easeInOut: transitions.easing.easeInOut,
  duration: { fast: 140, base: 220, slow: 340, chart: 700 },
  /** Retícula de puntos del fondo de consola (casi imperceptible). */
  dotGrid: isLightTheme ? 'rgba(0,0,0,0.055)' : 'rgba(255,255,255,0.05)',
  dotGridSize: 22,
  dotGridImage: `radial-gradient(circle at 1px 1px, ${isLightTheme ? 'rgba(0,0,0,0.055)' : 'rgba(255,255,255,0.05)'} 1px, transparent 0)`,
  /** Halo sutil del acento para focos y elementos activos. */
  glowAccent: `0 0 0 1px ${alphaColor(colors.accent.main, 0.45)}, 0 0 18px ${alphaColor(colors.accent.main, 0.18)}`,
  glowSoft: `0 0 0 1px ${colors.border.strong}, 0 0 24px ${overlay(0.05)}`,
  /** Transición estándar de paneles que se muestran/ocultan. */
  panelTransition: `transform ${340}ms cubic-bezier(0.16, 1, 0.3, 1), opacity ${220}ms ease-out, width ${340}ms cubic-bezier(0.16, 1, 0.3, 1)`,
};

export const logoPaths = {
  horizontal: '/assets/logos/cwp-logo.svg',
  horizontalOnPrimary: '/assets/logos/cwp-logo.svg',
  light: '/assets/logos/cwp-logo.svg',
  dark: '/assets/logos/cwp-logo-dark.svg',
  lightPng: '/assets/logos/cwp-logo.svg',
  darkPng: '/assets/logos/cwp-logo-dark.svg',
  watermark: '/assets/logos/cwp-mark.svg',
  favicon: '/assets/logos/favicon.svg',
  mobile: '/assets/logos/cwp-mark.svg',
  mobileOnPrimary: '/assets/logos/cwp-mark.svg',
  vertical: '/assets/logos/cwp-logo.svg',
};

export const brandAssets = {
  loginHero: '',
  productName: 'CWP',
  productLongName: 'Cognition Workers Platform',
  companyName: 'Cognition Workers Platform',
};

export type { ThemeMode };

export function getThemeColors(mode: ThemeMode) {
  void mode;
  return {
    background: {
      default: colors.background.default,
      paper: colors.background.paper,
      secondary: colors.background.secondary,
      alternate: colors.background.secondary,
      hover: colors.background.button,
      dark: colors.background.dark,
    },
    text: {
      primary: colors.text.primary,
      secondary: colors.text.secondary,
      hint: colors.text.hint,
      disabled: colors.text.disabled,
      helper: colors.text.helper,
    },
  };
}

export const CHART_PALETTE = colors.chartPalette;

/** Compatibilidad legacy */
export const cwpTokens = {
  blue: colors.ink.main,
  teal: colors.text.primary,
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
