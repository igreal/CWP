/**
 * Estilo unificado de chips / etiquetas dentro de CorporateTable.
 * Fondo tintado por intent (alpha sobre badge.main), texto badge.dark y borde visible.
 */

import { type SxProps, type Theme } from '@mui/material/styles';
import { alphaColor, chip as chipTokens, colors, isLightTheme, typography } from './designTokens';

/** Claro: etiqueta mono en mayúsculas (chips con punto de la estética de referencia). */
const lightChipLabelSx = isLightTheme
  ? {
      fontFamily: typography.fontFamilyMono,
      textTransform: 'uppercase' as const,
      letterSpacing: '0.06em',
      fontWeight: typography.fontWeight.regular,
    }
  : {};

export type TableChipDensity = 'default' | 'small';

/** Forma badge vs chip clicable (toolbar, filtros de alarmas). */
export function getTableChipShapeSx(options?: {
  density?: TableChipDensity;
  interactive?: boolean;
}): Record<string, unknown> {
  const small = options?.density === 'small';
  const interactive = options?.interactive === true;

  if (interactive) {
    const h = chipTokens.heightInteractive;
    const fs = chipTokens.fontSize;
    return {
      height: h,
      minHeight: h,
      maxHeight: h,
      borderRadius: `${chipTokens.borderRadiusInteractive}px`,
      fontSize: fs,
      fontWeight: chipTokens.fontWeight,
      textTransform: chipTokens.textTransform,
      letterSpacing: chipTokens.letterSpacing,
      '& .MuiChip-label': {
        px: `${chipTokens.labelPaddingXInteractive}px`,
        py: `${chipTokens.labelPaddingYInteractive}px`,
        lineHeight: typography.lineHeight.tight,
        fontSize: fs,
        fontWeight: chipTokens.fontWeight,
        textTransform: chipTokens.textTransform,
        letterSpacing: chipTokens.letterSpacing,
      },
      '& .MuiChip-icon': { ml: 0.75, mr: -0.25 },
    };
  }

  const h = small ? chipTokens.heightSmall : chipTokens.height;
  const px = small ? chipTokens.labelPaddingXSmall : chipTokens.labelPaddingX;
  const fs = small ? chipTokens.fontSizeSmall : chipTokens.fontSize;
  return {
    height: h,
    minHeight: h,
    maxHeight: h,
    borderRadius: `${chipTokens.borderRadius}px`,
    fontSize: fs,
    fontWeight: chipTokens.fontWeight,
    textTransform: chipTokens.textTransform,
    letterSpacing: chipTokens.letterSpacing,
    '& .MuiChip-label': {
      px: `${px}px`,
      py: `${chipTokens.labelPaddingY}px`,
      lineHeight: 1.2,
      fontSize: fs,
      fontWeight: chipTokens.fontWeight,
      textTransform: chipTokens.textTransform,
      letterSpacing: chipTokens.letterSpacing,
      ...lightChipLabelSx,
    },
    '& .MuiChip-icon': { ml: 0.5, mr: -0.25 },
  };
}

export type TableChipIntent = 'neutral' | 'success' | 'warning' | 'error' | 'info' | 'primary' | 'accent';

export type TableChipAppearance = {
  backgroundColor: string;
  color: string;
  border: string;
  /** Claro: color del punto de estado (fondo neutro, el color va en el punto). */
  dot?: string;
};

const intentToBadgeKey: Record<
  Exclude<TableChipIntent, 'neutral'>,
  keyof typeof colors.badge
> = {
  success: 'success',
  warning: 'warning',
  error: 'error',
  info: 'info',
  primary: 'accent',
  accent: 'accentSecondary',
};

/** Paleta rotativa para valores categóricos (familia tipología, ubicación, etc.). */
const CATEGORICAL_INTENTS: TableChipIntent[] = ['info', 'accent', 'primary', 'warning', 'success'];

export function getTableChipAppearance(
  intent: TableChipIntent = 'neutral',
  outlined = false
): TableChipAppearance {
  if (isLightTheme) {
    const dot =
      intent === 'neutral' ? colors.text.disabled : colors.badge[intentToBadgeKey[intent]].main;
    return {
      backgroundColor: colors.background.secondary,
      color: colors.text.primary,
      border: `1px solid ${outlined ? colors.border.strong : colors.border.subtle}`,
      dot,
    };
  }

  if (intent === 'neutral') {
    return {
      backgroundColor: colors.badge.neutral.subtle,
      color: colors.badge.neutral.contrastText,
      border: `1px solid ${colors.border.strong}`,
    };
  }

  const key = intentToBadgeKey[intent];
  const badge = colors.badge[key];

  return {
    backgroundColor: alphaColor(badge.main, outlined ? 0.16 : 0.28),
    color: badge.dark,
    border: `1px solid ${alphaColor(badge.main, outlined ? 0.55 : 0.45)}`,
  };
}

/** Aplica color semántico por encima de variantes MUI (filled/outlined por defecto). */
export function buildTableChipColorSx(appearance: TableChipAppearance): Record<string, unknown> {
  const { backgroundColor, color, border, dot } = appearance;
  const fs = chipTokens.fontSize;
  const labelSx = {
    color,
    fontSize: fs,
    fontWeight: chipTokens.fontWeight,
    textTransform: chipTokens.textTransform,
    letterSpacing: chipTokens.letterSpacing,
    ...lightChipLabelSx,
  };
  const dotSx = dot
    ? {
        '&::before': {
          content: '""',
          width: 6,
          height: 6,
          ml: 1,
          mr: -0.5,
          borderRadius: '50%',
          flexShrink: 0,
          backgroundColor: dot,
        },
        '&:has(.MuiChip-icon)::before': { display: 'none' },
      }
    : {};

  return {
    backgroundColor,
    color,
    border,
    boxShadow: 'none',
    fontSize: fs,
    fontWeight: chipTokens.fontWeight,
    textTransform: chipTokens.textTransform,
    letterSpacing: chipTokens.letterSpacing,
    '&.MuiChip-root': { backgroundColor, color, border, boxShadow: 'none' },
    '&.MuiChip-filled': { backgroundColor, color, border, boxShadow: 'none' },
    '&.MuiChip-outlined': { backgroundColor, color, border, boxShadow: 'none' },
    '& .MuiChip-label': labelSx,
    '& .MuiChip-icon': { color: dot ?? color },
    ...dotSx,
  };
}

export function getCategoricalChipIntent(index: number): TableChipIntent {
  return CATEGORICAL_INTENTS[Math.abs(index) % CATEGORICAL_INTENTS.length];
}

const TABLE_CHIP_INTENTS: TableChipIntent[] = [
  'neutral',
  'success',
  'warning',
  'error',
  'info',
  'primary',
  'accent',
];

/** Colores semánticos para CorporateTableChip vía data-chip-intent (gana a MUI filled default). */
export function getTableCellCorporateChipColorSx(
  tableBodyCellSelector: string
): Record<string, SxProps<Theme>> {
  const overrides: Record<string, SxProps<Theme>> = {};

  for (const intent of TABLE_CHIP_INTENTS) {
    const appearance = getTableChipAppearance(intent);
    const base = `${tableBodyCellSelector} .corporate-table-chip[data-chip-intent="${intent}"]`;
    const force = {
      backgroundColor: `${appearance.backgroundColor} !important`,
      color: `${appearance.color} !important`,
      border: `${appearance.border} !important`,
      boxShadow: 'none',
    };
    overrides[base] = {
      ...buildTableChipColorSx(appearance),
      ...force,
      '&.MuiChip-root': force,
      '&.MuiChip-filled': force,
      '&.MuiChip-outlined': force,
      '& .MuiChip-label': { color: `${appearance.color} !important` },
      '& .MuiChip-icon': { color: `${appearance.dot ?? appearance.color} !important` },
      ...(appearance.dot ? { '&::before': { backgroundColor: `${appearance.dot} !important` } } : {}),
    };
  }

  return overrides;
}

/** Selectores para chips MUI legacy dentro de celdas de tabla (sin CorporateTableChip). */
export function getTableCellLegacyChipColorSx(
  tableBodyCellSelector: string
): Record<string, SxProps<Theme>> {
  const muiColors: Array<[string, TableChipIntent]> = [
    ['Default', 'neutral'],
    ['Primary', 'primary'],
    ['Secondary', 'accent'],
    ['Error', 'error'],
    ['Info', 'info'],
    ['Success', 'success'],
    ['Warning', 'warning'],
  ];

  const overrides: Record<string, SxProps<Theme>> = {};

  for (const [muiColor, intent] of muiColors) {
    const appearance = getTableChipAppearance(intent);
    const base = `${tableBodyCellSelector} .MuiChip-root.MuiChip-color${muiColor}`;
    overrides[base] = buildTableChipColorSx(appearance);
    overrides[`${base}.MuiChip-outlined`] = buildTableChipColorSx(appearance);
  }

  return overrides;
}

export function getTableChipAppearanceByIndex(index: number): TableChipAppearance {
  const intent = CATEGORICAL_INTENTS[Math.abs(index) % CATEGORICAL_INTENTS.length];
  return getTableChipAppearance(intent);
}

export function getTableChipSxByIndex(index: number, outlined = false): SxProps<Theme> {
  const intent = CATEGORICAL_INTENTS[Math.abs(index) % CATEGORICAL_INTENTS.length];
  return getTableChipSx(intent, outlined);
}

export function getTableChipSx(
  intent: TableChipIntent = 'neutral',
  outlined = false
): SxProps<Theme> {
  const appearance = getTableChipAppearance(intent, outlined);
  return {
    ...buildTableChipColorSx(appearance),
    boxSizing: 'border-box',
    ...getTableChipShapeSx(),
  };
}

/** Mapea `color` habitual de MUI Chip a intent corporativo. */
export function muiChipColorToIntent(
  color?: 'default' | 'primary' | 'secondary' | 'error' | 'info' | 'success' | 'warning' | string
): TableChipIntent {
  switch (color) {
    case 'success':
      return 'success';
    case 'warning':
      return 'warning';
    case 'error':
      return 'error';
    case 'info':
      return 'info';
    case 'secondary':
      return 'accent';
    case 'primary':
      return 'primary';
    default:
      return 'neutral';
  }
}
