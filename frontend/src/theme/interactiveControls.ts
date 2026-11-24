/**
 * Sistema unificado de controles interactivos CWP.
 * Altura, tipografía, bordes, hover y estados compartidos entre botones, selects, toggles, etc.
 */

import { alpha, Theme, ThemeOptions } from '@mui/material/styles';
import type { SxProps } from '@mui/material';
import { colors, isLightTheme, typography, shadows, transitions, control as controlTokens, fontSizePx } from './designTokens';
import { getCorporateButtonFilterPresetStyles } from './buttonStyles';
import {
  buildTableChipColorSx,
  getTableChipAppearance,
  getTableChipShapeSx,
  muiChipColorToIntent,
} from './tableChipStyles';

type PaletteMode = 'light' | 'dark';

const lh = typography.lineHeight;
const fw = typography.fontWeight;

/** Métricas compartidas de controles clicables */
export const interactiveControl = {
  height: controlTokens.height,
  heightSmall: controlTokens.heightDense,
  heightLarge: controlTokens.heightLarge,
  borderRadius: controlTokens.radius,
  paddingX: controlTokens.paddingXButton,
  paddingXSmall: controlTokens.paddingX,
  fontSize: controlTokens.fontSize,
  fontSizeSmall: controlTokens.fontSizeDense,
  labelFontSize: fontSizePx(controlTokens.labelFontSize),
  fontWeight: typography.fontWeight.semibold,
  fontWeightLabel: typography.fontWeight.medium,
  fontWeightControl: typography.fontWeight.regular,
  iconSize: controlTokens.iconSize,
  iconSizeSmall: controlTokens.iconSizeDense,
  borderColor: colors.border.strong,
  borderColorSubtle: colors.border.subtle,
  hoverBg: alpha(colors.primary.main, 0.06),
  hoverBgStrong: alpha(colors.primary.main, 0.12),
  selectedBg: alpha(colors.primary.main, 0.08),
  focusBorderWidth: 2,
  disabledOpacity: 0.45,
  transition: `all ${transitions.duration.standard}ms ${transitions.easing.easeInOut}`,
} as const;

const ic = interactiveControl;

/** Altura fija (32px) de botones en toolbar — igual que OutlinedInput sizeSmall. */
export const toolbarActionControlSx = {
  height: ic.heightSmall,
  minHeight: ic.heightSmall,
  maxHeight: ic.heightSmall,
  boxSizing: 'border-box',
} as const;

/** IconButton cuadrado en toolbar — alineado con search, selects y fechas. */
export const toolbarIconButtonSx = {
  ...toolbarActionControlSx,
  width: ic.heightSmall,
  minWidth: ic.heightSmall,
  maxWidth: ic.heightSmall,
  padding: 0,
  flexShrink: 0,
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  '& .MuiSvgIcon-root': {
    fontSize: ic.iconSizeSmall,
  },
} as const;

/**
 * Alinea botones e iconos con inputs outlined en PageToolbar / FilterBar.
 * Usar en el contenedor flex que agrupa filtros y acciones.
 */
export const pageToolbarControlAlignSx = {
  '& .MuiFormControl-root, & .MuiTextField-root, & .MuiAutocomplete-root': {
    m: 0,
    flex: '0 0 auto',
    maxWidth: '100%',
  },
  '& .corporate-segmented-field, & .corporate-toolbar-toggle-group': {
    flexShrink: 0,
    overflow: 'visible',
  },
  '& .MuiButton-root:not(.MuiToggleButton-root)': toolbarActionControlSx,
  '& .MuiIconButton-root': toolbarIconButtonSx,
} as const;

/** Controles en fila de filtros (sin padding; el contenedor padre aporta espacio al label). */
export const filterToolbarControlsSx = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-end',
  gap: 1.5,
  overflow: 'visible',
  '& > *': {
    flex: '0 0 auto',
    maxWidth: '100%',
  },
  ...pageToolbarControlAlignSx,
} as const;

/** Fila de filtros en toolbar/card: espacio superior para labels outlined flotantes. */
export const filterToolbarRowSx = {
  ...filterToolbarControlsSx,
  pt: 2.5,
  overflow: 'visible',
} as const;

/** Ancho mínimo del selector de mes civil (cabe «Septiembre» / «September»). */
export const PERIOD_MONTH_FIELD_MIN_WIDTH_PX = 172;

/** Ancho mínimo del selector de año numérico (4 dígitos). */
export const PERIOD_YEAR_FIELD_MIN_WIDTH_PX = 96;

/** Ancho mínimo cuando el valor mostrado es una etiqueta («Personalizado», «Todas», mes largo). */
export const PERIOD_OPTION_LABEL_MIN_WIDTH_PX = 140;

/** Campos outlined sin label (búsqueda con placeholder): sin notch MUI ni hueco del fieldset. */
export const outlinedFieldNoLabelSx = {
  '& .MuiOutlinedInput-notchedOutline': {
    top: 0,
  },
  '& .MuiOutlinedInput-notchedOutline legend': {
    width: 0,
    maxWidth: 0.01,
    padding: 0,
    fontSize: 0,
    lineHeight: 0,
  },
} as const;

/** Input de texto en toolbar (no select): centrado vertical sin line-height = altura. */
export const toolbarOutlinedTextInputSx = {
  lineHeight: lh.small,
  height: 'auto',
  flex: 1,
  minWidth: 0,
  minHeight: 0,
  padding: '0 12px',
  boxSizing: 'border-box',
} as const;

/** Altura unificada de OutlinedInput en toolbars (search, select, fecha). */
export const toolbarOutlinedFieldSx = {
  '& .MuiOutlinedInput-root': {
    height: ic.heightSmall,
    minHeight: ic.heightSmall,
    maxHeight: ic.heightSmall,
    boxSizing: 'border-box',
    display: 'flex',
    alignItems: 'center',
    padding: 0,
    paddingTop: 0,
    paddingBottom: 0,
    '&.MuiInputBase-adornedStart': {
      paddingLeft: 0,
    },
    '&.MuiInputBase-adornedEnd': {
      paddingRight: 0,
    },
  },
  '& .MuiOutlinedInput-input': {
    ...toolbarOutlinedTextInputSx,
  },
  /** Sufijos de texto (°C, unidades): el valor no debe estirarse; no aplica a toggles con IconButton. */
  '& .MuiOutlinedInput-root.MuiInputBase-adornedEnd:not(.MuiInputBase-adornedStart):not(:has(.MuiIconButton-root)) .MuiOutlinedInput-input':
    {
      flex: '0 1 auto',
      width: 'auto',
      minWidth: '2.5em',
      paddingRight: '4px',
    },
  /** Contraseña / clear: input ocupa el ancho; adorno anclado a la derecha. */
  '& .MuiOutlinedInput-root.MuiInputBase-adornedEnd:has(.MuiIconButton-root) .MuiOutlinedInput-input': {
    flex: 1,
    minWidth: 0,
    width: 'auto',
  },
  '& .MuiOutlinedInput-root.MuiInputBase-adornedEnd:has(.MuiIconButton-root) .MuiInputAdornment-positionEnd': {
    marginLeft: 'auto',
    flexShrink: 0,
  },
  '& .MuiOutlinedInput-inputAdornedEnd': {
    paddingRight: '4px',
  },
  '& .MuiOutlinedInput-inputAdornedStart': {
    paddingLeft: '8px',
  },
  '& .MuiInputAdornment-positionStart': {
    marginLeft: '12px',
    marginRight: 0,
  },
  '& .MuiInputAdornment-positionEnd': {
    marginRight: '8px',
  },
  '& .MuiSelect-select': {
    minHeight: `${ic.heightSmall}px !important`,
    height: `${ic.heightSmall}px !important`,
    lineHeight: `${ic.heightSmall}px`,
    boxSizing: 'border-box',
    display: 'block',
    paddingTop: 0,
    paddingBottom: 0,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  '& .MuiInputAdornment-root': {
    alignItems: 'center',
    alignSelf: 'center',
    height: 'auto',
    maxHeight: ic.heightSmall,
    flexShrink: 0,
  },
} as const;

/**
 * Select compacto en toolbar: ancho natural (minWidth calculado en CorporateTextField).
 * No usar flex-grow: estira el campo y abre huecos enormes entre filtros.
 */
export const corporateSelectAutoWidthSx = {
  width: 'auto',
  maxWidth: '100%',
  flex: '0 0 auto',
  flexShrink: 0,
  '& .MuiOutlinedInput-root': {
    width: 'auto',
  },
  '& .MuiSelect-select, & .MuiAutocomplete-input': {
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
    display: 'block',
  },
  '& .MuiInputLabel-root': {
    maxWidth: '100%',
    overflow: 'visible',
    textOverflow: 'clip',
  },
} as const;

/** @deprecated El minWidth lo calcula CorporateTextField. Solo usar para forzar un piso extra si hace falta. */
export function getToolbarSelectFieldSx(minWidth?: number) {
  return {
    ...(minWidth != null ? { minWidth } : {}),
  } as const;
}

/** Ancho fijo de campos de búsqueda en toolbars y barras de filtros */
export const SEARCH_FIELD_WIDTH_PX = 480;

/** Estilos del OutlinedInput de búsqueda (aplicar en el root del input, no en TextField). */
export const searchOutlinedInputSx = {
  width: SEARCH_FIELD_WIDTH_PX,
  maxWidth: '100%',
  flex: '0 0 auto',
  height: ic.heightSmall,
  minHeight: ic.heightSmall,
  maxHeight: ic.heightSmall,
  boxSizing: 'border-box',
  display: 'inline-flex',
  alignItems: 'center',
  padding: 0,
  fontSize: ic.fontSizeSmall,
  fontWeight: ic.fontWeightControl,
  fontFamily: typography.fontFamily,
  backgroundColor: colors.background.paper,
  overflow: 'hidden',
  '& fieldset, & .MuiOutlinedInput-notchedOutline': {
    top: 0,
    legend: {
      width: 0,
      maxWidth: 0,
      padding: 0,
      fontSize: 0,
      lineHeight: 0,
    },
  },
  '& .MuiOutlinedInput-input': {
    padding: '0 8px 0 0 !important',
    height: `${ic.heightSmall}px !important`,
    minHeight: `${ic.heightSmall}px !important`,
    maxHeight: `${ic.heightSmall}px !important`,
    lineHeight: `${ic.heightSmall}px !important`,
    boxSizing: 'border-box',
    flex: '1 1 auto',
    minWidth: 0,
  },
  '& .MuiInputAdornment-root': {
    height: ic.heightSmall,
    maxHeight: ic.heightSmall,
    alignItems: 'center',
    alignSelf: 'center',
    margin: 0,
    flexShrink: 0,
  },
  '& .MuiInputAdornment-positionStart': {
    marginLeft: '10px',
    marginRight: '4px',
  },
  '& .MuiInputAdornment-positionEnd': {
    marginRight: '4px',
  },
  '& .MuiOutlinedInput-input::placeholder': {
    opacity: 1,
    color: colors.text.secondary,
  },
} as const;

/** Compatibilidad con TextField legacy — preferir CorporateToolbarSearchField. */
export const searchFieldSx = {
  width: SEARCH_FIELD_WIDTH_PX,
  maxWidth: '100%',
  flex: '0 0 auto',
  '& .MuiOutlinedInput-root': searchOutlinedInputSx,
} as const;

const buttonIconSizeSx = {
  '& .MuiButton-startIcon > *:nth-of-type(1), & .MuiButton-endIcon > *:nth-of-type(1)': {
    fontSize: ic.iconSize,
  },
};

/** Padding horizontal estándar de botones y toggles (12px) */
const actionPaddingSmall = `4px ${controlTokens.paddingX}px`;

/** Barra segmentada — solo toggles de vista en PageHeader (píldora) */
const toggleBarStyle = {
  background: colors.primary.main,
  foreground: colors.primary.contrastText,
  divider: isLightTheme ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)',
  hoverBg: isLightTheme ? 'rgba(255, 255, 255, 0.24)' : 'rgba(0, 0, 0, 0.12)',
} as const;

/** Radio píldora del toggle de encabezado (32px → 16px) */
const viewTogglePillRadius = ic.heightSmall / 2;

/**
 * Contenedor negro/rojo para toggles de vistas equivalentes en PageHeader (`CorporateViewToggleGroup`).
 * No usar en filtros de toolbar ni para ver ↔ configurar (usar `CorporateConfigModeButton`).
 */
function viewToggleGroupContainerSx(_theme: Theme) {
  return {
    display: 'inline-flex',
    alignItems: 'stretch',
    flexWrap: 'nowrap' as const,
    width: 'fit-content',
    maxWidth: '100%',
    gap: 0,
    borderRadius: `${viewTogglePillRadius}px`,
    border: 'none',
    backgroundColor: toggleBarStyle.background,
    p: 0,
    overflow: 'hidden',
    '& .MuiToggleButtonGroup-grouped': {
      margin: 0,
      border: 'none',
      flex: '0 0 auto',
      width: 'auto',
      '&:not(:first-of-type)': {
        marginLeft: 0,
        borderLeft: `1px solid ${toggleBarStyle.divider}`,
      },
    },
    '& .MuiToggleButton-root': {
      flex: '0 0 auto',
      minWidth: 'unset',
      width: 'auto',
      whiteSpace: 'nowrap' as const,
      ...actionSizeSmallSx,
      padding: actionPaddingSmall,
      border: 'none !important',
      borderRadius: 0,
      backgroundColor: toggleBarStyle.background,
      color: toggleBarStyle.foreground,
      fontWeight: fw.regular,
      lineHeight: 1,
      '&:hover': {
        color: toggleBarStyle.foreground,
        backgroundColor: toggleBarStyle.hoverBg,
      },
      '&.Mui-selected': {
        color: colors.primary.contrastText,
        backgroundColor: colors.primary.main,
        fontWeight: fw.semibold,
        '&:hover': {
          backgroundColor: colors.primary.dark,
        },
      },
      '&.Mui-disabled': {
        opacity: ic.disabledOpacity,
        color: alpha(toggleBarStyle.foreground, 0.45),
      },
    },
  };
}

/** Segmentos internos — compartido por toolbar outlined y CorporateSegmentedField */
function toolbarSegmentedToggleSegmentsSx(
  theme: Theme,
  segmentRadius: number,
  segmentHeight = ic.heightSmall - 6
) {
  const isDark = theme.palette.mode === 'dark';

  return {
    '& .MuiToggleButtonGroup-grouped': {
      margin: 0,
      border: 'none !important',
      borderRadius: `${segmentRadius}px !important`,
      flex: '0 0 auto',
      width: 'auto',
      '&:not(:first-of-type)': {
        marginLeft: '0 !important',
        borderLeft: 'none !important',
      },
    },
    '& .MuiToggleButton-root': {
      flex: '0 0 auto',
      minWidth: 'unset',
      width: 'auto',
      minHeight: segmentHeight,
      maxHeight: segmentHeight,
      height: segmentHeight,
      px: 1.25,
      py: 0,
      border: 'none !important',
      borderRadius: `${segmentRadius}px !important`,
      fontFamily: typography.fontFamily,
      fontSize: ic.fontSizeSmall,
      fontWeight: ic.fontWeightControl,
      lineHeight: 1.2,
      textTransform: 'none' as const,
      whiteSpace: 'nowrap' as const,
      color: `${isDark ? 'rgba(255,255,255,0.87)' : colors.text.primary} !important`,
      backgroundColor: 'transparent !important',
      transition: ic.transition,
      '& .MuiSvgIcon-root': {
        margin: 0,
        fontSize: ic.iconSizeSmall,
      },
      '&:hover': {
        backgroundColor: `${isDark ? alpha(colors.primary.main, 0.12) : ic.hoverBg} !important`,
        color: `${isDark ? '#fff' : colors.text.primary} !important`,
      },
      '&.Mui-selected': {
        backgroundColor: `${colors.primary.main} !important`,
        color: `${colors.primary.contrastText} !important`,
        fontWeight: ic.fontWeight,
        '&:hover': {
          backgroundColor: `${colors.primary.dark} !important`,
          color: `${colors.primary.contrastText} !important`,
        },
      },
      '&.Mui-disabled': {
        opacity: ic.disabledOpacity,
      },
    },
  };
}

/** Métricas compartidas size="small" — tamaño estándar de la plataforma (32px) */
const actionSizeSmallSx = {
  height: ic.heightSmall,
  minHeight: ic.heightSmall,
  maxHeight: ic.heightSmall,
  boxSizing: 'border-box' as const,
  fontSize: ic.fontSizeSmall,
  fontWeight: fw.medium,
  lineHeight: lh.tight,
};

/** Métricas size="medium" — solo cuando se pide explícitamente (36px); tipografía igual que small */
const actionSizeMediumSx = {
  minHeight: ic.height,
  maxHeight: ic.height,
  fontSize: ic.fontSizeSmall,
  fontWeight: ic.fontWeight,
  lineHeight: lh.tight,
};

const actionSizeSmallIconSx = {
  '& .MuiButton-startIcon > *:nth-of-type(1), & .MuiButton-endIcon > *:nth-of-type(1)': {
    fontSize: ic.iconSizeSmall,
  },
  '& .MuiSvgIcon-root': {
    fontSize: ic.iconSizeSmall,
  },
};

/** Espaciado icono–texto estilo startIcon de MUI (referencia unificada) */
const actionStartIconSpacingSx = {
  marginLeft: -2,
  marginRight: 8,
};

const actionButtonIconSx = {
  display: 'inline-flex',
  alignItems: 'center',
  ...actionSizeSmallIconSx,
};

/** ToggleButton: replica el espaciado visual de Button + startIcon */
const actionToggleIconLayoutSx = {
  display: 'inline-flex',
  alignItems: 'center',
  ...actionSizeSmallIconSx,
  '& .MuiSvgIcon-root:not(:only-child)': actionStartIconSpacingSx,
};

/** Métricas del toggle de vista (PageHeader): barra negra + segmento rojo activo */
const viewToggleMetrics = {
  paddingX: controlTokens.paddingX,
  iconGap: 5,
  iconSize: 16,
} as const;

/**
 * Toggle de vista con icono + etiqueta (PageHeader.actions).
 * Ver `CorporateViewToggleGroup` — no usar ToggleButtonGroup suelto con iconos inline.
 */
export function getCorporateViewToggleGroupSx(
  theme: Theme,
  extra?: SxProps<Theme>
): SxProps<Theme> {
  return {
    ...viewToggleGroupContainerSx(theme),
    '&.corporate-view-toggle-group': {
      width: 'fit-content',
    },
    '&.corporate-view-toggle-group .MuiToggleButton-root': {
      padding: 0,
      minWidth: 0,
      minHeight: ic.heightSmall,
      maxHeight: ic.heightSmall,
      height: ic.heightSmall,
      lineHeight: 1,
      fontSize: ic.fontSizeSmall,
      letterSpacing: 0,
      // Anula márgenes de icono del tema global (ToggleButton suelto)
      '& .MuiSvgIcon-root': {
        margin: 0,
        fontSize: viewToggleMetrics.iconSize,
        width: viewToggleMetrics.iconSize,
        height: viewToggleMetrics.iconSize,
      },
    },
    '& .corporate-view-toggle-content': {
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      gap: `${viewToggleMetrics.iconGap}px`,
      height: ic.heightSmall,
      minHeight: ic.heightSmall,
      paddingLeft: `${viewToggleMetrics.paddingX}px`,
      paddingRight: `${viewToggleMetrics.paddingX}px`,
      boxSizing: 'border-box',
    },
    '& .corporate-view-toggle-icon': {
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      flexShrink: 0,
      lineHeight: 0,
    },
    '& .corporate-view-toggle-label': {
      display: 'inline-block',
      whiteSpace: 'nowrap',
      fontSize: ic.fontSizeSmall,
      fontWeight: 'inherit',
      lineHeight: 1.2,
    },
    ...(extra as object),
  };
}

/** Transform del label outlined encogido. Sin `scale()` para evitar recorte de ascendentes (ñ, acentos). */
export const corporateOutlinedLabelShrinkTransform = 'translate(14px, -9px) scale(1)';

/** Padding horizontal compartido entre label flotante y hueco del borde (legend). */
export const corporateOutlinedNotchPaddingX = '5px';

/**
 * Hueco del borde outlined (fieldset legend) alineado al label flotante.
 * La tipografía del legend debe coincidir con la del label encogido para que MUI calcule bien el ancho.
 */
export function getCorporateOutlinedNotchLegendSx() {
  return {
    '& .MuiOutlinedInput-notchedOutline legend': {
      fontSize: `${ic.fontSizeSmall}px`,
      fontWeight: ic.fontWeightLabel,
      lineHeight: 1.5,
      padding: `0 ${corporateOutlinedNotchPaddingX}`,
    },
    '& .MuiOutlinedInput-notchedOutline legend span': {
      display: 'inline-block',
      paddingInline: '1px',
    },
  } as const;
}

/**
 * Etiqueta flotante unificada para OutlinedInput.
 * Sin fondo en el label: el hueco del borde lo marca el notch (`legend` del fieldset).
 * CorporateTextField fuerza `InputLabelProps.shrink`; misma métrica en text, select y multiline.
 */
export function getCorporateOutlinedLabelSx(_theme?: Theme) {
  const shrunkLabelFontSize = ic.fontSizeSmall;
  return {
    transform: corporateOutlinedLabelShrinkTransform,
    transformOrigin: 'top left' as const,
    fontSize: ic.labelFontSize,
    fontWeight: ic.fontWeightLabel,
    lineHeight: 1.5,
    maxWidth: '100%',
    zIndex: 1,
    overflow: 'visible',
    whiteSpace: 'nowrap' as const,
    backgroundColor: 'transparent',
    '&.Mui-focused': {
      transform: corporateOutlinedLabelShrinkTransform,
    },
    '&.MuiInputLabel-shrink': {
      transform: corporateOutlinedLabelShrinkTransform,
      fontSize: shrunkLabelFontSize,
      zIndex: 1,
      padding: `0 ${corporateOutlinedNotchPaddingX}`,
      marginLeft: 0,
      backgroundColor: 'transparent',
      lineHeight: 1.5,
      overflow: 'visible',
      whiteSpace: 'nowrap' as const,
    },
  };
}

/** @deprecated Usar `getCorporateOutlinedLabelSx(theme)` en overrides con acceso al tema. */
export const corporateOutlinedLabelSx = getCorporateOutlinedLabelSx({
  palette: { background: { paper: colors.background.paper } },
} as Theme);

/** OutlinedInput multiline (misma tipografía que el resto de controles small) */
export function multilineOutlinedInputSx(small = true) {
  return {
    // !important: sizeSmall del tema clava height/maxHeight a 32px y overflow:visible.
    // Sin esto el texto se pinta fuera del recuadro y tapa lo que hay debajo.
    height: 'auto !important',
    minHeight: small ? 56 : 72,
    maxHeight: 'none !important',
    alignItems: 'flex-start' as const,
    overflow: 'hidden',
    paddingTop: '14px',
    paddingBottom: '4px',
    '& .MuiOutlinedInput-input': {
      padding: small ? '8px 12px' : '12px 14px',
      height: 'auto !important',
      minHeight: small ? 40 : 52,
      display: 'block',
      boxSizing: 'border-box' as const,
      lineHeight: lh.body,
      fontSize: ic.fontSizeSmall,
      fontWeight: ic.fontWeightControl,
      overflowY: 'auto !important',
      resize: 'none',
      wordBreak: 'break-word' as const,
    },
    '& .MuiOutlinedInput-input::placeholder': {
      fontSize: ic.fontSizeSmall,
      fontWeight: ic.fontWeightControl,
      opacity: 1,
    },
  };
}

/**
 * TextField multiline que crece con el contenido y luego hace scroll interno.
 * Anula la altura fija (32px) y el overflow:visible de OutlinedInput sizeSmall.
 */
export function growingMultilineFieldSx(maxHeightRem = 18) {
  return {
    '& .MuiOutlinedInput-root': {
      alignItems: 'flex-start',
      overflow: 'hidden',
      height: 'auto !important',
      minHeight: 56,
      maxHeight: 'none !important',
      py: 1,
    },
    '& .MuiOutlinedInput-input, & .MuiOutlinedInput-inputMultiline': {
      minHeight: '0 !important',
      height: 'auto !important',
      maxHeight: `${maxHeightRem}rem`,
      overflowY: 'auto !important',
      resize: 'none',
      lineHeight: 1.45,
      wordBreak: 'break-word',
      boxSizing: 'border-box',
      py: 0.5,
    },
  } as const;
}

/** Estilos internos del área Select dentro de un OutlinedInput */
const selectInnerSx = {
  display: 'block',
  boxSizing: 'border-box' as const,
  minHeight: 'unset',
  height: '100%',
  lineHeight: `${ic.heightSmall}px`,
  paddingTop: 0,
  paddingBottom: 0,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
};

/** Campo OutlinedInput de solo lectura que abre un popover (fecha, rango). */
export function getPickerTriggerFieldSx(minWidth?: number | string) {
  const widthStyles =
    minWidth !== undefined
      ? typeof minWidth === 'number'
        ? { minWidth, width: minWidth, maxWidth: minWidth }
        : { minWidth }
      : {};
  return {
    ...widthStyles,
    '& .MuiOutlinedInput-root': { cursor: 'pointer' },
    '& .MuiOutlinedInput-input': { cursor: 'pointer' },
  };
}

/** Ancho mínimo del rango «DD/MM/YYYY – DD/MM/YYYY» + adorno (toolbar visualizador). */
export const APP_DATE_RANGE_FIELD_WIDTH_PX = 268;

/**
 * Estilos del selector de rango en toolbar.
 * Anula la regla de suffix corto (`flex: 0 1 auto`) para que el valor llene el ancho fijo
 * y la flecha quede pegada al borde derecho, sin hueco intermedio.
 */
export function getDateRangePickerFieldSx(widthPx: number = APP_DATE_RANGE_FIELD_WIDTH_PX) {
  return {
    flex: '0 0 auto',
    maxWidth: '100%',
    ...getPickerTriggerFieldSx(widthPx),
    '& .MuiOutlinedInput-root.MuiInputBase-adornedEnd:not(.MuiInputBase-adornedStart):not(:has(.MuiIconButton-root)) .MuiOutlinedInput-input':
      {
        flex: '1 1 0',
        minWidth: 0,
        width: '100%',
        overflow: 'hidden',
        textOverflow: 'clip',
        whiteSpace: 'nowrap',
        paddingRight: '6px',
      },
    '& .MuiInputAdornment-positionEnd': {
      marginLeft: 0,
      marginRight: '8px',
      flexShrink: 0,
    },
  } as const;
}

/** Select / input denso en paneles de fecha y filtros compactos */
export function getDenseSelectInputSx(theme: Theme) {
  const isDark = theme.palette.mode === 'dark';
  return {
    minHeight: ic.heightSmall,
    maxHeight: ic.heightSmall,
    fontFamily: typography.fontFamily,
    fontSize: ic.fontSizeSmall,
    fontWeight: ic.fontWeightControl,
    color: theme.palette.text.primary,
    backgroundColor: theme.palette.background.paper,
    borderRadius: `${ic.borderRadius}px`,
    '& .MuiOutlinedInput-notchedOutline': {
      borderColor: alpha(colors.primary.main, isDark ? 0.2 : 0.12),
    },
    '&:hover .MuiOutlinedInput-notchedOutline': {
      borderColor: alpha(colors.primary.main, isDark ? 0.32 : 0.22),
    },
    '&.Mui-focused .MuiOutlinedInput-notchedOutline': {
      borderColor: colors.primary.main,
      borderWidth: ic.focusBorderWidth,
    },
    '& .MuiSelect-select': {
      ...selectInnerSx,
      py: 0,
    },
  };
}

/** Botón preset denso (atajos de fecha en paneles de calendario) — delega en filterPreset píldora. */
export function getDensePresetButtonSx(theme: Theme) {
  return getCorporateButtonFilterPresetStyles('neutral', undefined, theme.palette.mode === 'dark');
}

export const filterBarBorder = `1px solid ${alpha(colors.primary.main, 0.12)}`;

function hoverBgForMode(isDark: boolean) {
  return isDark ? alpha(colors.primary.light, 0.12) : ic.hoverBg;
}

function selectedBgForMode(isDark: boolean) {
  return isDark ? alpha(colors.primary.light, 0.2) : ic.selectedBg;
}

/** Estilos de botón deshabilitado (todas las variantes) */
export const buttonDisabledStyles = {
  '&.Mui-disabled': {
    opacity: ic.disabledOpacity,
    cursor: 'not-allowed',
    color: colors.text.disabled,
    WebkitTextFillColor: colors.text.disabled,
    '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
      color: colors.text.disabled,
    },
  },
};

/** Estilos base de MuiButton (32px — tamaño estándar) */
export const buttonBaseStyles = {
  fontFamily: typography.fontFamily,
  fontWeight: fw.medium,
  fontSize: ic.fontSizeSmall,
  lineHeight: lh.tight,
  /** Claro: botones pill (tinta sobre gris-blanco); oscuro conserva el radio de control. */
  borderRadius: isLightTheme ? controlTokens.radiusButton : ic.borderRadius,
  height: ic.heightSmall,
  minHeight: ic.heightSmall,
  maxHeight: ic.heightSmall,
  boxSizing: 'border-box',
  padding: actionPaddingSmall,
  boxShadow: 'none',
  textTransform: 'none' as const,
  transition: ic.transition,
  ...actionButtonIconSx,
  '& .MuiButton-startIcon svg, & .MuiButton-endIcon svg': {
    color: 'inherit',
  },
  ...buttonDisabledStyles,
};

/** OutlinedInput / Select / Autocomplete — borde y foco homogéneos */
export function outlinedInputStyles(isDark: boolean) {
  const dividerColor = isDark ? 'rgba(255,255,255,0.12)' : colors.border.subtle;
  const controlFs = ic.fontSizeSmall;
  return {
    borderRadius: ic.borderRadius,
    fontFamily: typography.fontFamily,
    fontSize: controlFs,
    fontWeight: ic.fontWeightControl,
    color: isDark ? '#fff' : colors.text.primary,
    backgroundColor: isDark ? 'rgba(255,255,255,0.06)' : colors.background.paper,
    minHeight: ic.height,
    transition: ic.transition,
    '&.MuiOutlinedInput-sizeSmall': {
      minHeight: ic.heightSmall,
    },
    '& fieldset': { borderColor: ic.borderColor, transition: ic.transition },
    '&:hover fieldset': { borderColor: isDark ? 'rgba(255,255,255,0.4)' : colors.text.secondary },
    '&.Mui-focused fieldset': {
      borderColor: colors.primary.main,
      borderWidth: ic.focusBorderWidth,
    },
    '&.Mui-disabled': {
      opacity: ic.disabledOpacity,
      '& fieldset': { borderColor: dividerColor },
    },
    display: 'flex',
    alignItems: 'center',
    '&:not(.MuiOutlinedInput-sizeSmall) .MuiOutlinedInput-input': {
      padding: '0 12px',
      height: '100%',
      boxSizing: 'border-box' as const,
      lineHeight: `${ic.height}px`,
      fontSize: controlFs,
      fontWeight: ic.fontWeightControl,
    },
    '& .MuiOutlinedInput-input::placeholder': {
      fontSize: controlFs,
      fontWeight: ic.fontWeightControl,
      color: isDark ? 'rgba(255,255,255,0.5)' : colors.text.hint,
      opacity: 1,
    },
    '& .MuiSelect-select': {
      ...selectInnerSx,
      fontSize: controlFs,
      fontWeight: ic.fontWeightControl,
    },
    ...getCorporateOutlinedNotchLegendSx(),
  };
}

export type CorporateToggleToolbarOptions = {
  /** Permite partir línea en toolbars con muchas opciones */
  flexWrap?: boolean;
};

/**
 * Guía toggles de vista vs pestañas (ver docs/frontend/DISENO_UNIFICACION.md):
 * - Vistas equivalentes (calendario/lista, tabla/cuadrícula) → `CorporateViewToggleGroup` en `PageHeader.actions`.
 * - Ver ↔ configurar (modo principal vs edición) → `CorporateConfigModeButton` (engranaje) en `PageHeader.actions`.
 * - Navegación entre subvistas complejas (varios análisis, sistemas físicos distintos) → MUI `<Tabs>` bajo el header.
 * - Frecuencia/agregación dentro de un filtro → `getCorporateSegmentedFieldGroupSx` (CorporateSegmentedField).
 */

/**
 * Toggle segmentado en toolbars de filtros — contorno outlined como inputs (CorporateTextField).
 * Ver `CorporateToolbarToggleGroup`. No usar barra negra (reservada al encabezado).
 */
export function getCorporateToolbarToggleGroupSx(
  theme: Theme,
  options?: CorporateToggleToolbarOptions
): SxProps<Theme> {
  const isDark = theme.palette.mode === 'dark';
  const segmentRadius = Math.max(ic.borderRadius - 2, 2);
  const wrap = Boolean(options?.flexWrap);

  return {
    ...toolbarSegmentedToggleSegmentsSx(theme, segmentRadius),
    display: 'inline-flex',
    alignItems: 'center',
    flexWrap: wrap ? ('wrap' as const) : ('nowrap' as const),
    rowGap: wrap ? 0.5 : undefined,
    gap: 0.5,
    width: 'fit-content',
    maxWidth: '100%',
    minHeight: ic.heightSmall,
    height: wrap ? 'auto' : ic.heightSmall,
    boxSizing: 'border-box',
    p: '3px',
    borderRadius: `${ic.borderRadius}px`,
    border: `1px solid ${ic.borderColor}`,
    backgroundColor: isDark ? 'rgba(255,255,255,0.06)' : colors.background.paper,
    transition: ic.transition,
    '&:hover': {
      borderColor: isDark ? 'rgba(255,255,255,0.4)' : colors.text.secondary,
    },
  };
}

/** @deprecated Usar `getCorporateToolbarToggleGroupSx` o `CorporateToolbarToggleGroup` */
export function getCorporateToggleToolbarGroupSx(
  theme: Theme,
  options?: CorporateToggleToolbarOptions
) {
  return getCorporateToolbarToggleGroupSx(theme, options);
}

export type CorporateSegmentedFieldOptions = {
  /** Scroll horizontal cuando hay muchas opciones (toolbar). */
  scrollable?: boolean;
};

/**
 * Segmentos dentro de un OutlinedInput (frecuencia, agregación).
 * Apariencia alineada con CorporateTextField / AppDateField — sin barra negra de toggles de vista.
 */
export function getCorporateSegmentedFieldGroupSx(
  theme: Theme,
  options?: CorporateSegmentedFieldOptions
) {
  const segmentRadius = Math.max(ic.borderRadius - 2, 2);
  const scrollable = Boolean(options?.scrollable);
  /** Más bajo que toolbar toggle: deja aire bajo el label y sobre el borde inferior (contenedor 32px). */
  const segmentHeight = ic.heightSmall - 12;

  return {
    display: 'inline-flex',
    flexWrap: 'nowrap' as const,
    alignItems: 'center',
    gap: 0.375,
    border: 'none !important',
    borderRadius: 0,
    backgroundColor: 'transparent !important',
    p: 0,
    m: 0,
    width: scrollable ? 'max-content' : 'fit-content',
    maxWidth: '100%',
    minHeight: segmentHeight,
    maxHeight: segmentHeight,
    height: segmentHeight,
    ...(scrollable
      ? {
          overflowX: 'auto' as const,
          overflowY: 'hidden' as const,
          flexWrap: 'nowrap' as const,
          scrollbarWidth: 'thin' as const,
          '&::-webkit-scrollbar': { height: 4 },
        }
      : {}),
    ...toolbarSegmentedToggleSegmentsSx(theme, segmentRadius, segmentHeight),
  };
}

/** Overrides MUI para homogeneizar controles clicables en toda la plataforma */
export function getInteractiveComponentOverrides(mode: PaletteMode): ThemeOptions['components'] {
  const isDark = mode === 'dark';
  const dividerColor = isDark ? 'rgba(255,255,255,0.12)' : colors.border.subtle;
  const hoverBg = hoverBgForMode(isDark);
  const selectedBg = selectedBgForMode(isDark);
  const outlined = outlinedInputStyles(isDark);

  return {
    MuiButton: {
      defaultProps: { disableElevation: true, size: 'small' },
      styleOverrides: {
        root: {
          ...(buttonBaseStyles as Record<string, unknown>),
          '&:hover': { boxShadow: 'none' },
        },
        startIcon: actionStartIconSpacingSx,
        endIcon: {
          marginLeft: 8,
          marginRight: -2,
        },
        sizeSmall: {
          ...actionSizeSmallSx,
          padding: actionPaddingSmall,
          ...actionButtonIconSx,
        },
        sizeMedium: {
          ...actionSizeMediumSx,
          padding: '6px 16px',
          ...buttonIconSizeSx,
        },
        sizeLarge: {
          minHeight: ic.heightLarge,
          maxHeight: ic.heightLarge,
          padding: '8px 20px',
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeight,
          ...buttonIconSizeSx,
        },
        contained: {
          backgroundColor: colors.primary.main,
          color: colors.primary.contrastText,
          '&:hover:not(.Mui-disabled)': {
            backgroundColor: colors.primary.dark,
            boxShadow: 'none',
          },
          '&.Mui-disabled': {
            backgroundColor: isDark ? 'rgba(255,255,255,0.12)' : colors.neutral.light,
          },
        },
        containedSecondary: {
          backgroundColor: colors.accentSecondary.main,
          color: colors.accentSecondary.contrastText,
          '&:hover:not(.Mui-disabled)': { backgroundColor: colors.accentSecondary.dark },
        },
        containedSuccess: {
          '&:hover:not(.Mui-disabled)': { backgroundColor: colors.success.dark },
        },
        containedError: {
          '&:hover:not(.Mui-disabled)': { backgroundColor: colors.error.dark },
        },
        outlined: {
          borderColor: ic.borderColor,
          color: isDark ? '#fff' : colors.text.primary,
          borderWidth: ic.focusBorderWidth - 1,
          '&:hover:not(.Mui-disabled)': {
            backgroundColor: hoverBg,
            borderColor: colors.primary.main,
          },
        },
        outlinedPrimary: {
          borderColor: alpha(colors.primary.main, 0.5),
          color: colors.primary.main,
          '&:hover:not(.Mui-disabled)': {
            backgroundColor: hoverBg,
            borderColor: colors.primary.main,
          },
        },
        outlinedSecondary: {
          borderColor: alpha(colors.accentSecondary.main, 0.55),
          color: colors.accentSecondary.dark,
          '&:hover:not(.Mui-disabled)': {
            backgroundColor: colors.badge.info.light,
            borderColor: colors.accentSecondary.main,
          },
        },
        outlinedError: {
          borderColor: alpha(colors.error.main, 0.45),
          color: colors.error.main,
          '&:hover:not(.Mui-disabled)': {
            backgroundColor: colors.error.light,
            borderColor: colors.error.main,
          },
        },
        text: {
          color: colors.primary.main,
          '&:hover:not(.Mui-disabled)': { backgroundColor: hoverBg },
        },
        textError: {
          color: colors.error.main,
          '&:hover:not(.Mui-disabled)': { backgroundColor: colors.error.light },
        },
      },
    },
    MuiIconButton: {
      styleOverrides: {
        root: {
          borderRadius: ic.borderRadius,
          padding: 8,
          color: isDark ? '#fff' : colors.icon.default,
          transition: ic.transition,
          '&:hover': {
            backgroundColor: hoverBg,
            color: colors.icon.highlighted,
          },
          '&.Mui-disabled': { opacity: ic.disabledOpacity, color: colors.text.disabled },
        },
        sizeSmall: {
          ...toolbarIconButtonSx,
        },
        sizeLarge: { padding: 10 },
      },
    },
    MuiToggleButton: {
      defaultProps: { size: 'small' },
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamily,
          textTransform: 'none',
          color: isDark ? 'rgba(255,255,255,0.72)' : colors.text.secondary,
          borderColor: ic.borderColor,
          borderRadius: isDark ? ic.borderRadius : controlTokens.radiusButton,
          padding: actionPaddingSmall,
          transition: ic.transition,
          ...actionSizeSmallSx,
          ...actionToggleIconLayoutSx,
          fontWeight: fw.regular,
          '&:hover': {
            backgroundColor: hoverBg,
            color: colors.primary.main,
          },
          '&.Mui-selected': {
            backgroundColor: colors.primary.main,
            color: colors.primary.contrastText,
            borderColor: colors.primary.main,
            fontWeight: fw.semibold,
            '&:hover': { backgroundColor: colors.primary.dark },
          },
          '&.Mui-disabled': { opacity: ic.disabledOpacity },
        },
        sizeSmall: {
          ...actionSizeSmallSx,
          padding: actionPaddingSmall,
          ...actionToggleIconLayoutSx,
          fontWeight: fw.regular,
        },
        sizeMedium: {
          ...actionSizeMediumSx,
          padding: `6px ${controlTokens.paddingXButton}px`,
          py: 0,
          fontWeight: fw.medium,
          '& .MuiSvgIcon-root': { fontSize: ic.iconSize },
        },
      },
    },
    MuiToggleButtonGroup: {
      styleOverrides: {
        root: {
          width: 'fit-content',
          maxWidth: '100%',
          ...(isDark
            ? {}
            : {
                gap: 2,
                padding: 2,
                borderRadius: controlTokens.radiusButton,
                backgroundColor: colors.background.secondary,
                border: `1px solid ${colors.border.subtle}`,
              }),
        },
        grouped: isDark
          ? {}
          : {
              border: 'none',
              margin: 0,
              borderRadius: `${controlTokens.radiusButton}px !important`,
              '&:not(:first-of-type)': { marginLeft: 0, borderLeft: 'none' },
            },
      },
    },
    MuiCheckbox: {
      defaultProps: { color: 'primary', size: 'small' },
      styleOverrides: {
        root: {
          color: ic.borderColor,
          padding: 6,
          borderRadius: `${ic.borderRadius}px`,
          transition: ic.transition,
          '&:hover': { backgroundColor: hoverBg },
          '&.Mui-checked': { color: colors.primary.main },
          '&.Mui-disabled': { opacity: ic.disabledOpacity, color: colors.text.disabled },
        },
      },
    },
    MuiRadio: {
      defaultProps: { color: 'primary', size: 'small' },
      styleOverrides: {
        root: {
          color: ic.borderColor,
          padding: 6,
          transition: ic.transition,
          '&:hover': { backgroundColor: hoverBg },
          '&.Mui-checked': { color: colors.primary.main },
          '&.Mui-disabled': { opacity: ic.disabledOpacity },
        },
      },
    },
    MuiSwitch: {
      defaultProps: { color: 'primary', size: 'small' },
      styleOverrides: {
        root: {
          width: controlTokens.switchWidth,
          height: controlTokens.switchHeight,
          padding: 0,
          margin: 0,
          overflow: 'visible',
          '& .MuiSwitch-switchBase': {
            padding: controlTokens.switchPadding,
            transition: ic.transition,
            '&.Mui-checked': {
              transform: `translateX(${controlTokens.switchWidth - controlTokens.switchThumb - controlTokens.switchPadding * 2}px)`,
              color: colors.primary.contrastText,
              '& + .MuiSwitch-track': {
                backgroundColor: colors.primary.main,
                opacity: 1,
              },
            },
            '&.Mui-disabled': { opacity: ic.disabledOpacity },
          },
          '& .MuiSwitch-thumb': {
            width: controlTokens.switchThumb,
            height: controlTokens.switchThumb,
            boxShadow: shadows[1],
          },
          '& .MuiSwitch-track': {
            borderRadius: controlTokens.switchHeight / 2,
            backgroundColor: isDark ? 'rgba(255,255,255,0.3)' : colors.neutral.dark,
            opacity: 1,
          },
        },
        sizeSmall: {
          width: controlTokens.switchWidth,
          height: controlTokens.switchHeight,
          '& .MuiSwitch-switchBase': {
            padding: controlTokens.switchPadding,
            '&.Mui-checked': {
              transform: `translateX(${controlTokens.switchWidth - controlTokens.switchThumb - controlTokens.switchPadding * 2}px)`,
            },
          },
          '& .MuiSwitch-thumb': {
            width: controlTokens.switchThumb,
            height: controlTokens.switchThumb,
          },
        },
      },
    },
    MuiFormControlLabel: {
      styleOverrides: {
        root: {
          marginLeft: 0,
          marginRight: 0,
          gap: 8,
          alignItems: 'center',
          minHeight: ic.heightSmall,
          '& .MuiSwitch-root, & .MuiCheckbox-root': {
            margin: 0,
          },
        },
        labelPlacementStart: {
          marginRight: 0,
          marginLeft: 0,
        },
        label: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          lineHeight: lh.small,
          color: isDark ? '#fff' : colors.text.primary,
          '&.Mui-disabled': { color: colors.text.disabled },
        },
      },
    },
    MuiFormControl: {
      styleOverrides: {
        root: {
          overflow: 'visible',
          '& .MuiFormLabel-root': {
            fontFamily: typography.fontFamily,
            fontSize: ic.labelFontSize,
            fontWeight: ic.fontWeightLabel,
            color: isDark ? 'rgba(255,255,255,0.72)' : colors.text.secondary,
          },
        },
      },
    },
    MuiInputLabel: {
      styleOverrides: {
        root: ({ theme: muiTheme }) => ({
          fontFamily: typography.fontFamily,
          color: isDark ? 'rgba(255,255,255,0.72)' : colors.text.secondary,
          ...getCorporateOutlinedLabelSx(muiTheme),
          '&.Mui-focused': {
            color: colors.primary.main,
          },
        }),
        sizeSmall: {
          fontSize: ic.labelFontSize,
        },
      },
    },
    MuiFormHelperText: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          lineHeight: lh.small,
          color: colors.text.helper,
          marginTop: 4,
          marginBottom: 2,
          marginLeft: 14,
          marginRight: 14,
          display: 'block',
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          ...outlined,
          overflow: 'visible',
        },
        sizeSmall: ({ ownerState }: { ownerState?: { multiline?: boolean } }) => {
          if (ownerState?.multiline) {
            return {
              height: 'auto',
              minHeight: 56,
              maxHeight: 'none',
              boxSizing: 'border-box' as const,
              fontSize: ic.fontSizeSmall,
              fontWeight: ic.fontWeightControl,
              display: 'flex',
              alignItems: 'flex-start',
              overflow: 'hidden',
            };
          }
          return {
          height: ic.heightSmall,
          minHeight: ic.heightSmall,
          maxHeight: ic.heightSmall,
          boxSizing: 'border-box',
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          display: 'flex',
          alignItems: 'center',
          overflow: 'visible',
          padding: 0,
          paddingTop: 0,
          paddingBottom: 0,
          '&.MuiInputBase-adornedStart, &.MuiInputBase-adornedEnd': {
            height: ic.heightSmall,
            minHeight: ic.heightSmall,
            maxHeight: ic.heightSmall,
            paddingTop: 0,
            paddingBottom: 0,
            paddingLeft: 0,
            paddingRight: 0,
          },
          '& .MuiInputAdornment-positionStart': {
            marginLeft: '12px',
            marginRight: 0,
          },
          '& .MuiInputAdornment-positionEnd': {
            marginRight: '8px',
          },
          '& .MuiOutlinedInput-input': {
            ...toolbarOutlinedTextInputSx,
          },
          '&.MuiInputBase-adornedEnd:not(.MuiInputBase-adornedStart):not(:has(.MuiIconButton-root)) .MuiOutlinedInput-input':
            {
              flex: '0 1 auto',
              width: 'auto',
              minWidth: '2.5em',
              paddingRight: '4px',
            },
          '&.MuiInputBase-adornedEnd:has(.MuiIconButton-root) .MuiOutlinedInput-input': {
            flex: 1,
            minWidth: 0,
            width: 'auto',
          },
          '&.MuiInputBase-adornedEnd:has(.MuiIconButton-root) .MuiInputAdornment-positionEnd': {
            marginLeft: 'auto',
            flexShrink: 0,
          },
          '& .MuiOutlinedInput-inputAdornedStart': {
            paddingLeft: '8px',
          },
          '& .MuiOutlinedInput-inputAdornedEnd': {
            paddingRight: '4px',
          },
          '& .MuiInputAdornment-root': {
            alignItems: 'center',
            alignSelf: 'center',
            height: 'auto',
            maxHeight: ic.heightSmall,
            flexShrink: 0,
          },
          '& .MuiSelect-select': {
            ...selectInnerSx,
            fontSize: ic.fontSizeSmall,
            fontWeight: ic.fontWeightControl,
            minHeight: `${ic.heightSmall}px !important`,
            height: `${ic.heightSmall}px !important`,
            lineHeight: `${ic.heightSmall}px`,
            paddingTop: 0,
            paddingBottom: 0,
          },
          };
        },
      },
    },
    MuiSelect: {
      styleOverrides: {
        root: {
          borderRadius: ic.borderRadius,
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
        },
        select: {
          ...selectInnerSx,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
        },
      },
    },
    MuiAutocomplete: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-root.MuiInputBase-sizeSmall': {
            minHeight: ic.heightSmall,
            maxHeight: ic.heightSmall,
            paddingTop: 0,
            paddingBottom: 0,
            fontSize: ic.fontSizeSmall,
            '& .MuiAutocomplete-input': {
              padding: '0 12px',
            },
          },
          '& .MuiOutlinedInput-root:not(.MuiInputBase-sizeSmall)': {
            minHeight: ic.height,
            paddingTop: 0,
            paddingBottom: 0,
            fontSize: ic.fontSizeSmall,
          },
        },
        option: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          minHeight: ic.heightSmall,
          '&:hover': { backgroundColor: hoverBg },
          '&[aria-selected="true"]': {
            backgroundColor: selectedBg,
            fontWeight: ic.fontWeight,
          },
        },
        tag: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightLabel,
          borderRadius: ic.borderRadius - 2,
        },
      },
    },
    MuiMenuItem: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          minHeight: ic.heightSmall,
          transition: ic.transition,
          '&:hover': { backgroundColor: hoverBg },
          '&.Mui-selected': {
            backgroundColor: selectedBg,
            fontWeight: ic.fontWeight,
            '&:hover': { backgroundColor: ic.hoverBgStrong },
          },
          '&.Mui-disabled': { opacity: ic.disabledOpacity },
        },
      },
    },
    MuiListItemText: {
      styleOverrides: {
        primary: {
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          lineHeight: lh.small,
        },
        secondary: {
          fontSize: ic.fontSizeSmall,
          lineHeight: lh.small,
        },
      },
    },
    MuiListItemButton: {
      styleOverrides: {
        root: {
          borderRadius: ic.borderRadius,
          transition: ic.transition,
          '&:hover': { backgroundColor: hoverBg },
          '&.Mui-selected': {
            backgroundColor: selectedBg,
            borderLeft: `3px solid ${colors.primary.main}`,
            fontWeight: ic.fontWeight,
            '&:hover': { backgroundColor: ic.hoverBgStrong },
          },
        },
      },
    },
    MuiChip: {
      defaultProps: { size: 'small' },
      styleOverrides: {
        root: ({ ownerState }) => {
          const interactive = Boolean(ownerState.clickable || ownerState.onDelete);
          return {
            fontFamily: typography.fontFamily,
            fontWeight: ic.fontWeightLabel,
            fontSize: ic.fontSizeSmall,
            transition: ic.transition,
            ...getTableChipShapeSx({ interactive }),
            ...(!isDark && !interactive && ownerState.color && ownerState.color !== 'default'
              ? buildTableChipColorSx(
                  getTableChipAppearance(
                    muiChipColorToIntent(ownerState.color),
                    ownerState.variant === 'outlined'
                  )
                )
              : {}),
          };
        },
        sizeSmall: {
          fontSize: ic.fontSizeSmall,
        },
        clickable: {
          '&:hover': { backgroundColor: hoverBg },
        },
        filled: {
          '&.MuiChip-clickable:hover': {
            backgroundColor: isDark ? 'rgba(255,255,255,0.12)' : colors.neutral.main,
          },
        },
        outlined: {
          borderColor: ic.borderColor,
        },
      },
    },
    MuiTablePagination: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          color: colors.text.secondary,
        },
        selectLabel: { fontSize: ic.fontSizeSmall },
        displayedRows: { fontSize: ic.fontSizeSmall },
        select: { fontSize: ic.fontSizeSmall },
      },
    },
    MuiPaginationItem: {
      styleOverrides: {
        root: {
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          borderRadius: ic.borderRadius,
          minWidth: ic.heightSmall,
          height: ic.heightSmall,
          transition: ic.transition,
          '&:hover': { backgroundColor: hoverBg },
          '&.Mui-selected': {
            backgroundColor: colors.primary.main,
            color: colors.primary.contrastText,
            fontWeight: ic.fontWeight,
            '&:hover': { backgroundColor: colors.primary.dark },
          },
        },
      },
    },
    MuiButtonGroup: {
      styleOverrides: {
        root: {
          borderRadius: ic.borderRadius,
          boxShadow: 'none',
          '& .MuiButton-root': {
            borderColor: ic.borderColor,
          },
        },
      },
    },
    MuiFab: {
      styleOverrides: {
        root: {
          boxShadow: shadows[2],
          fontFamily: typography.fontFamily,
          fontWeight: ic.fontWeight,
          textTransform: 'none',
          '&:hover': { boxShadow: shadows[3] },
        },
      },
    },
    MuiMenu: {
      styleOverrides: {
        paper: {
          borderRadius: `${ic.borderRadius}px`,
          boxShadow: shadows[2],
          border: `1px solid ${dividerColor}`,
        },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          minHeight: ic.height,
          fontFamily: typography.fontFamily,
          fontSize: ic.fontSizeSmall,
          fontWeight: ic.fontWeightControl,
          lineHeight: lh.tight,
          textTransform: 'none',
          padding: '8px 16px',
          color: isDark ? 'rgba(255,255,255,0.72)' : colors.tab.default,
          transition: ic.transition,
          '&.Mui-selected': {
            color: colors.tab.selected,
            fontWeight: ic.fontWeight,
          },
          ...(isDark
            ? {}
            : {
                minHeight: 32,
                margin: '6px 2px',
                padding: '6px 14px',
                borderRadius: controlTokens.radiusButton,
                '&:hover': { backgroundColor: hoverBg },
                '&.Mui-selected': {
                  color: colors.primary.contrastText,
                  backgroundColor: colors.primary.main,
                  fontWeight: ic.fontWeight,
                },
              }),
        },
      },
    },
    MuiTabs: {
      styleOverrides: {
        root: { minHeight: ic.height },
        indicator: isDark
          ? { height: 2, backgroundColor: colors.primary.main }
          : { display: 'none' },
      },
    },
    MuiSvgIcon: {
      styleOverrides: {
        fontSizeSmall: { fontSize: ic.iconSizeSmall },
        fontSizeMedium: { fontSize: ic.iconSize },
        fontSizeLarge: { fontSize: 24 },
      },
    },
  };
}
