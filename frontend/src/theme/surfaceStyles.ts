/**
 * Estilos de superficies (paneles, diálogos) — CWP
 */

import { SxProps, Theme } from '@mui/material/styles';
import { callout, cardShadow, cardShadowHover, colors, isLightTheme, overlay, control, page, spacing as sp, typography } from './designTokens';

/**
 * Espaciado de diálogos en unidades MUI (theme.spacing = 4px).
 * Horizontal 24px en diálogos; PageShell usa p: 3 (12px). Cuerpo vertical 16px; acciones 12px.
 */
export const dialogSpacing = {
  px: sp.xxl / sp.unit,
  titlePy: sp.xl / sp.unit,
  contentPy: sp.xl / sp.unit,
  actionsPy: sp.lg / sp.unit,
  actionsGap: sp.md / sp.unit,
  headerGap: sp.md / sp.unit,
  /** Entre campos apilados (16px) */
  formGap: sp.xl / sp.unit,
  /** Entre secciones DialogSection (24px) */
  sectionGap: sp.xxl / sp.unit,
} as const;

/**
 * Padding del panel de filtros (`PageToolbar`, `FilterBar`).
 * Laterales y superior alineados al bloque de contenido (16px); inferior algo más compacto (12px).
 */
export const pageToolbarSurfacePaddingSx = {
  px: sp.xl / sp.unit,
  pt: sp.xl / sp.unit,
  pb: sp.lg / sp.unit,
} as const;

/** Panel de filtros / toolbar de página */
export function panelSurfaceSx(theme: Theme) {
  return {
    ...pageToolbarSurfacePaddingSx,
    borderRadius: isLightTheme ? CARD_RADIUS_PX : `${control.radiusPanel}px`,
    border: '1px solid',
    borderColor: theme.palette.divider,
    backgroundColor: isLightTheme
      ? colors.background.paper
      : (theme.custom?.colors?.neutral?.light ?? colors.neutral.light),
    boxShadow: cardShadow,
  };
}

export type CompactCalloutVariant = 'brand' | 'info' | 'warning';

/** Aviso compacto en formularios o bloques de ayuda (14px en el hijo). */
export function compactCalloutSx(variant: CompactCalloutVariant = 'brand'): SxProps<Theme> {
  const tone = callout[variant];
  return {
    p: callout.padding,
    borderRadius: `${callout.radius}px`,
    borderLeft: `${callout.borderWidth}px solid ${tone.border}`,
    backgroundColor: tone.background,
    maxWidth: '100%',
  };
}

/** PaperProps de diálogos (opcional; el tema ya define paper) */
export function dialogPaperSx(extra?: Record<string, unknown>) {
  return {
    borderRadius: `${control.radiusDialog}px`,
    minWidth: 320,
    ...extra,
  };
}

/** Stack vertical para formularios dentro de diálogos (FilterBar / PageToolbar usan gap: 2) */
export function dialogFormStackSx() {
  return {
    display: 'flex',
    flexDirection: 'column' as const,
    gap: dialogSpacing.formGap,
  };
}

/**
 * Espaciado de pantallas de autenticación (login, recuperar contraseña…).
 * Alineado con diálogos: 24px horizontal, 16px entre campos, 24px entre secciones.
 */
export const authSpacing = {
  px: dialogSpacing.px,
  py: dialogSpacing.contentPy,
  sectionGap: sp.xxl / sp.unit,
  headerGap: dialogSpacing.headerGap,
  titleGap: sp.sm / sp.unit,
  fieldGap: dialogSpacing.formGap,
  actionsGap: dialogSpacing.actionsGap,
  linkGap: sp.lg / sp.unit,
} as const;

export function authPaperPaddingSx() {
  return {
    px: authSpacing.px,
    py: authSpacing.py,
  };
}

export function authHeaderStackSx() {
  return {
    display: 'flex',
    flexDirection: 'column' as const,
    alignItems: 'center',
    textAlign: 'center' as const,
    gap: authSpacing.headerGap,
  };
}

export function authTitleStackSx() {
  return {
    display: 'flex',
    flexDirection: 'column' as const,
    alignItems: 'center',
    gap: authSpacing.titleGap,
  };
}

export function authFormStackSx() {
  return {
    display: 'flex',
    flexDirection: 'column' as const,
    gap: authSpacing.fieldGap,
  };
}

export function authFooterLinksSx() {
  return {
    display: 'flex',
    flexDirection: 'column' as const,
    alignItems: 'center',
    gap: authSpacing.linkGap,
  };
}

/** Oculta el icono nativo de revelar contraseña (p. ej. Edge) cuando hay toggle propio. */
export function hideNativePasswordRevealSx() {
  return {
    '& .MuiInputBase-input::-ms-reveal, & .MuiInputBase-input::-ms-clear': {
      display: 'none',
    },
    '& .MuiInputBase-input::-webkit-credentials-auto-fill-button': {
      visibility: 'hidden',
      pointerEvents: 'none',
      position: 'absolute',
      width: 0,
      height: 0,
    },
  };
}

/** Contenedor interno con borde sutil (bloques de formulario) */
export function insetPanelSx(theme: Theme) {
  return {
    p: 2,
    borderRadius: `${control.radiusPanel}px`,
    border: '1px solid',
    borderColor: theme.palette.divider,
    bgcolor: 'action.hover',
  };
}

/** Alias explícito en px para sx sin multiplicador MUI */
export const CONTROL_RADIUS_PX = `${control.radius}px`;
export const PANEL_RADIUS_PX = `${control.radiusPanel}px`;
export const DIALOG_RADIUS_PX = `${control.radiusDialog}px`;
/** Bloques de página (`PageContentSection`, KPIs en card, tablas). Claro: radio de tarjeta «soft» (20px). */
export const CARD_RADIUS_PX = isLightTheme ? `${control.radiusCard}px` : PANEL_RADIUS_PX;

/**
 * Superficie de tarjeta: blanco + borde sutil; en claro añade la sombra suave
 * (`cardShadow`, y `cardShadowHover` si es interactiva).
 */
export function cardSurfaceSx(opts: { interactive?: boolean } = {}) {
  return {
    bgcolor: colors.background.paper,
    border: `1px solid ${colors.border.subtle}`,
    borderRadius: CARD_RADIUS_PX,
    boxShadow: cardShadow,
    ...(opts.interactive
      ? {
          transition: 'box-shadow 200ms ease-out, border-color 200ms ease-out',
          '&:hover': { boxShadow: cardShadowHover, borderColor: colors.border.strong },
        }
      : {}),
  } as const;
}

/** theme.spacing — alias de page.blockGap para grids y márgenes de bloque. */
export const PAGE_BLOCK_GAP = 2;

/** Separación entre bloques del encabezado (subtítulo → toolbar, toolbar → tabs). */
export const pageHeaderSlotSx = {
  mt: PAGE_BLOCK_GAP,
} as const;

/** Toolbar de filtros bajo pestañas dentro de `PageHeader.footer` (p. ej. FV, electricidad). */
export const pageToolbarFollowsTabsSx = {
  ...pageHeaderSlotSx,
  flexShrink: 0,
} as const;

/** Margen inferior de `PageToolbar` embebida en el cuerpo (subvista con filtros propios). */
export const pageToolbarSpacingBelowSx = {
  flexShrink: 0,
  mb: PAGE_BLOCK_GAP,
} as const;

/** Metadatos bajo toolbar en zona de cabecera (caption de periodo, chips, etc.). */
export const pageHeaderMetaSx = {
  display: 'block',
  mb: PAGE_BLOCK_GAP,
} as const;

/** Pestañas dentro de `PageHeader.footer` (sin margen inferior; lo aporta `PageHeader`). */
export const pageHeaderTabsSx = {
  borderBottom: 1,
  borderColor: 'divider',
} as const;

/** Pestañas de subvista bajo la zona de cabecera (fuera de `PageHeader.footer`). */
export const pageSubnavTabsSx = {
  ...pageHeaderTabsSx,
  mb: PAGE_BLOCK_GAP,
} as const;

/** Margen superior tras toolbar — mismo valor que `Grid spacing={PAGE_BLOCK_GAP}`. */
export const pageContentGridSx = {
  mt: PAGE_BLOCK_GAP,
} as const;

/** Área scrollable con bloques apilados (Stack/gap) bajo toolbar. */
export const pageContentAreaSx = {
  flex: 1,
  minHeight: 0,
  overflow: 'auto',
  display: 'flex',
  flexDirection: 'column',
  gap: PAGE_BLOCK_GAP,
  /** Evita que flex-shrink colapse bloques (gráficos, KPIs) por debajo de su altura natural. */
  '& > *': {
    flexShrink: 0,
  },
} as const;

/** Área flex sin scroll externo (tabla fillHeight dentro de PageContentSection). */
export const pageContentFlexAreaSx = {
  flex: 1,
  minHeight: 0,
  overflow: 'hidden',
  display: 'flex',
  flexDirection: 'column',
  gap: PAGE_BLOCK_GAP,
} as const;

/** Superficie estándar de bloque de página (solo forma; el padding va en CardContent). */
export const PAGE_SECTION_SX = { borderRadius: CARD_RADIUS_PX } as const;

/** Bloque de página a altura completa en rejillas (p. ej. FV, agua). */
export const PAGE_SECTION_FILL_SX = { ...PAGE_SECTION_SX, height: '100%' } as const;

/**
 * Padding interno de bloques de contenido (`MuiCardContent`).
 * 16px lateral/superior, 24px inferior — alineado al default MUI (sp.xl / sp.xxl).
 */
export const pageSectionCardContentSx = {
  p: sp.xl / sp.unit,
  '&:last-child': { pb: sp.xxl / sp.unit },
} as const;

/** Sombras de tarjeta: suaves en claro (`cardShadow` / `cardShadowHover`), planas en oscuro. */
export const brandCardShadow = {
  sm: cardShadow,
  md: cardShadowHover,
  hoverBg: overlay(0.04),
} as const;

/** Contenedor de icono en tarjetas de Resumen (equivalente a `.card__img-wrap`). */
export function resumenCardIconWrapSx(iconColor: string, backgroundColor: string): SxProps<Theme> {
  return {
    width: 40,
    height: 40,
    borderRadius: `${control.radiusPanel}px`,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
    bgcolor: backgroundColor,
    color: iconColor,
    border: '1px solid',
    borderColor: colors.border.subtle,
  };
}

function resumenSurfaceColors(theme: Theme) {
  const isDark = theme.palette.mode === 'dark';
  return {
    paper: isDark ? colors.background.dark : colors.background.paper,
    border: isDark ? colors.border.subtle : colors.border.subtle,
    borderStrong: isDark ? colors.border.strong : colors.border.strong,
    hoverBg: isDark ? 'rgba(255, 255, 255, 0.06)' : brandCardShadow.hoverBg,
    shadowSm: isDark ? 'none' : brandCardShadow.sm,
    shadowMd: isDark ? 'none' : brandCardShadow.md,
  };
}

/** Eyebrow editorial de secciones Resumen (categoría en naranja corporativo). */
export function resumenEyebrowSx(): SxProps<Theme> {
  return {
    display: 'block',
    color: colors.primary.main,
    letterSpacing: page.eyebrowLetterSpacing,
    fontWeight: typography.fontWeight.semibold,
    lineHeight: 1.4,
    mb: 0.25,
  };
}

/** Contenedor Paper con estilo de panel Resumen (VistaPlano, Vista3D, etc.). */
export function resumenWidgetPaperSx(theme: Theme): SxProps<Theme> {
  const surface = resumenSurfaceColors(theme);
  return {
    border: '1px solid',
    borderColor: surface.border,
    borderRadius: CARD_RADIUS_PX,
    bgcolor: surface.paper,
    boxShadow: surface.shadowSm,
  };
}

/** Tarjeta métrica de Resumen: fondo blanco, borde sutil, acento de estado en barra izquierda. */
export function resumenMetricCardSx(
  theme: Theme,
  opts: { saludAccentColor: string; clickable?: boolean }
): SxProps<Theme> {
  const { saludAccentColor, clickable = false } = opts;
  const surface = resumenSurfaceColors(theme);
  return {
    bgcolor: surface.paper,
    border: '1px solid',
    borderColor: surface.border,
    borderLeftWidth: 3,
    borderLeftColor: saludAccentColor,
    borderRadius: CARD_RADIUS_PX,
    boxShadow: surface.shadowSm,
    transition: 'box-shadow 0.2s ease, border-color 0.2s ease, background-color 0.2s ease, transform 0.15s ease',
    ...(clickable
      ? {
          '&:hover': {
            bgcolor: surface.hoverBg,
            borderColor: surface.borderStrong,
            boxShadow: surface.shadowMd,
            transform: 'translateY(-1px)',
          },
          '&:focus-visible': {
            outline: `2px solid ${colors.primary.main}`,
            outlineOffset: 2,
          },
        }
      : {}),
  };
}

/** Conector entre tarjetas del flujo (línea + punto rojo). */
export function resumenFlowConnectorSx(
  theme: Theme,
  orientation: 'horizontal' | 'vertical'
): SxProps<Theme> {
  const isHorizontal = orientation === 'horizontal';
  const surface = resumenSurfaceColors(theme);
  return {
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
    position: 'relative',
    ...(isHorizontal
      ? {
          width: 40,
          mx: 0.25,
          alignSelf: 'center',
          display: { xs: 'none', md: 'flex' },
        }
      : {
          height: 24,
          width: '100%',
          display: { xs: 'flex', md: 'none' },
          my: 0.25,
        }),
    '&::before': {
      content: '""',
      position: 'absolute',
      bgcolor: surface.border,
      ...(isHorizontal
        ? { left: 0, right: 0, top: '50%', height: '1px', transform: 'translateY(-50%)' }
        : { top: 0, bottom: 0, left: '50%', width: '1px', transform: 'translateX(-50%)' }),
    },
    '&::after': {
      content: '""',
      position: 'relative',
      zIndex: 1,
      width: 6,
      height: 6,
      borderRadius: '50%',
      bgcolor: colors.primary.main,
      boxShadow: `0 0 0 2px ${surface.paper}`,
    },
  };
}
