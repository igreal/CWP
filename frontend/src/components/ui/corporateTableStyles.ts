import type { SxProps, Theme } from '@mui/material';
import { chip as chipTokens, colors, isLightTheme, table as tableTokens, typography } from '../../theme/designTokens';
import {
  getTableCellCorporateChipColorSx,
  getTableCellLegacyChipColorSx,
  getTableChipAppearance,
  getTableChipShapeSx,
} from '../../theme/tableChipStyles';
import {
  CORPORATE_TABLE_EMPTY_CLASS,
  CORPORATE_TABLE_DETAIL_PANEL_CLASS,
  CORPORATE_TABLE_MULTILINE_CLASS,
} from './CorporateTableCells';

export type CorporateTableDensity = 'default' | 'small';

/** Truco de truncado en celdas: solo con table-layout: fixed + colgroup completo. */
function tableCellCollapseSx(fixedLayout: boolean): { minWidth: number; maxWidth: number } | Record<string, never> {
  return fixedLayout ? { minWidth: 0, maxWidth: 0 } : {};
}

/** Celda de acciones alineada como en Avisos y alertas. */
export const corporateTableActionsCellSx: SxProps<Theme> = {
  whiteSpace: 'nowrap',
  textAlign: 'center',
};

/** Cabecera con padding y altura acordes a la densidad de la tabla. */
export function getCorporateTableHeaderCellSx(
  density: CorporateTableDensity = 'default',
  options?: { fixedLayout?: boolean },
): SxProps<Theme> {
  const fixedLayout = options?.fixedLayout ?? false;
  const small = density === 'small';
  const rowH = small ? tableTokens.headerRowHeightSmall : tableTokens.headerRowHeight;
  const cellPad = small ? tableTokens.cellPaddingSmall : tableTokens.cellPadding;
  const headerFont = small ? tableTokens.headerFontSizeSmall : tableTokens.headerFontSize;

  return {
    fontWeight: 600,
    fontSize: headerFont,
    color: tableTokens.headerColor,
    ...(isLightTheme
      ? {
          fontFamily: typography.fontFamilyMono,
          fontWeight: typography.fontWeight.regular,
          textTransform: 'uppercase',
          letterSpacing: '0.06em',
          color: colors.text.secondary,
        }
      : {}),
    backgroundColor: tableTokens.headerBackground,
    borderBottom: tableTokens.headerBorderBottom,
    padding: cellPad,
    lineHeight: 1.3,
    boxSizing: 'border-box',
    height: rowH,
    maxHeight: rowH,
    minHeight: rowH,
    verticalAlign: 'middle',
    whiteSpace: 'nowrap',
    overflow: 'hidden',
    ...tableCellCollapseSx(fixedLayout),
  };
}

/** @deprecated Preferir `getCorporateTableHeaderCellSx(density)`. */
export const corporateTableHeaderCellSx: SxProps<Theme> = getCorporateTableHeaderCellSx('default');

function bodyLineHeightPx(density: CorporateTableDensity): number {
  const rowH = density === 'small' ? tableTokens.rowHeightSmall : tableTokens.rowHeight;
  const padY = density === 'small' ? 6 : 10;
  return rowH - padY * 2;
}

/**
 * Selectores acotados a filas directas del `<table>` (no subtablas anidadas en filas expandidas).
 * Clases MUI reales: `MuiTableHead-root` / `MuiTableBody-root` (no `MuiTableHead` / `MuiTableBody`).
 */
const tableHeadRow = '& .MuiTableHead-root > .MuiTableRow-root';
const tableHeadCell = `${tableHeadRow} > .MuiTableCell-root`;
const tableBodyRow = '& .MuiTableBody-root > .MuiTableRow-root';
const tableBodyCell = `${tableBodyRow} > .MuiTableCell-root`;

/**
 * Altura de fila aplicada en <td>, no en <tr> (las filas HTML ignoran height en muchos navegadores).
 */
export function getCorporateTableDensitySx(
  density: CorporateTableDensity = 'default',
  options?: { tableLayout?: 'auto' | 'fixed' }
): SxProps<Theme> {
  const tableLayout = options?.tableLayout ?? 'auto';
  const fixedLayout = tableLayout === 'fixed';
  const cellCollapse = tableCellCollapseSx(fixedLayout);
  const small = density === 'small';
  const headerFont = small ? tableTokens.headerFontSizeSmall : tableTokens.headerFontSize;
  const bodyFont = small ? tableTokens.bodyFontSizeSmall : tableTokens.bodyFontSize;
  const metaFont = small ? tableTokens.metaFontSizeSmall : tableTokens.metaFontSize;
  const cellPad = small ? tableTokens.cellPaddingSmall : tableTokens.cellPadding;
  const rowH = small ? tableTokens.rowHeightSmall : tableTokens.rowHeight;
  const headerRowH = small ? tableTokens.headerRowHeightSmall : tableTokens.headerRowHeight;
  const chipH = small ? tableTokens.chipHeightSmall : tableTokens.chipHeight;
  const chipFs = small ? tableTokens.chipFontSizeSmall : tableTokens.chipFontSize;
  const lineH = bodyLineHeightPx(density);
  const metaLineH = small ? 1.35 : 1.45;

  return {
    borderCollapse: 'collapse',
    tableLayout,
    width: '100%',
    [tableHeadCell]: {
      fontWeight: 600,
      fontSize: headerFont,
      color: tableTokens.headerColor,
      backgroundColor: tableTokens.headerBackground,
      borderBottom: tableTokens.headerBorderBottom,
      padding: cellPad,
      lineHeight: 1.3,
      boxSizing: 'border-box',
      verticalAlign: 'middle',
      height: headerRowH,
      maxHeight: headerRowH,
      minHeight: headerRowH,
      whiteSpace: 'nowrap',
      overflow: 'hidden',
      ...cellCollapse,
    },
    [`${tableHeadCell} .MuiIconButton-root`]: {
      padding: small ? 0.25 : 0.5,
    },
    [`${tableHeadCell} .MuiTableSortLabel-root`]: {
      maxWidth: '100%',
      minWidth: 0,
      fontSize: headerFont,
      color: tableTokens.headerColor,
      '&:hover': {
        color: tableTokens.headerColor,
      },
      '&.Mui-active': {
        color: tableTokens.headerColor,
        '&& .MuiTableSortLabel-icon': {
          color: tableTokens.headerColor,
          opacity: 1,
        },
      },
      '&& .MuiTableSortLabel-icon': {
        fontSize: headerFont,
        color: tableTokens.headerColor,
      },
    },
    [`${tableBodyRow}.${CORPORATE_TABLE_MULTILINE_CLASS}`]: {
      height: 'auto',
      minHeight: rowH,
      maxHeight: 'none',
    },
    [`${tableBodyRow}.${CORPORATE_TABLE_MULTILINE_CLASS} > .MuiTableCell-root`]: {
      height: 'auto',
      minHeight: rowH,
      maxHeight: 'none',
      whiteSpace: 'normal',
      overflow: 'visible',
      textOverflow: 'clip',
    },
    [`${tableBodyRow}.${CORPORATE_TABLE_MULTILINE_CLASS} > .MuiTableCell-root .MuiBox-root`]: {
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'inherit',
      flexWrap: 'wrap',
      maxWidth: '100%',
      gap: 0.25,
    },
    [`${tableBodyRow}.${CORPORATE_TABLE_MULTILINE_CLASS} > .MuiTableCell-root .MuiTypography-root`]: {
      display: 'block',
      whiteSpace: 'normal',
    },
    [`${tableBodyCell}.${CORPORATE_TABLE_EMPTY_CLASS}`]: {
      height: 'auto',
      minHeight: 96,
      maxHeight: 'none',
      whiteSpace: 'normal',
      overflow: 'visible',
      textOverflow: 'clip',
      py: 3,
    },
    [`${tableBodyCell}.${CORPORATE_TABLE_DETAIL_PANEL_CLASS}`]: {
      height: 'auto',
      minHeight: 0,
      maxHeight: 'none',
      padding: 0,
      borderBottom: 'none',
      backgroundColor: 'transparent',
      whiteSpace: 'normal',
      overflow: 'visible',
      textOverflow: 'clip',
    },
    [tableBodyCell]: {
      fontSize: bodyFont,
      color: tableTokens.bodyColor,
      padding: cellPad,
      height: rowH,
      maxHeight: rowH,
      minHeight: rowH,
      lineHeight: `${lineH}px`,
      verticalAlign: 'middle',
      boxSizing: 'border-box',
      backgroundColor: tableTokens.bodyRowBackground,
      borderBottom: (theme) => `1px solid ${theme.palette.divider}`,
      whiteSpace: 'nowrap',
      overflow: 'hidden',
      textOverflow: 'ellipsis',
      ...cellCollapse,
    },
    [`${tableBodyCell} .MuiTypography-body1, ${tableBodyCell} .MuiTypography-subtitle1, ${tableBodyCell} .MuiTypography-subtitle2`]: {
      fontSize: bodyFont,
      lineHeight: `${lineH}px`,
      margin: 0,
      color: tableTokens.bodyColor,
    },
    [`${tableBodyCell} .MuiTypography-body2`]: {
      fontSize: metaFont,
      lineHeight: metaLineH,
      margin: 0,
      color: tableTokens.bodyColorSecondary,
    },
    [`${tableBodyCell} .MuiTypography-caption`]: {
      fontSize: metaFont,
      lineHeight: metaLineH,
      margin: 0,
      color: tableTokens.bodyColorSecondary,
    },
    ...getTableCellCorporateChipColorSx(tableBodyCell),
    ...getTableCellLegacyChipColorSx(tableBodyCell),
    [`${tableBodyCell} .MuiChip-root:not(.MuiChip-clickable)`]: {
      margin: 0,
      verticalAlign: 'middle',
      fontSize: chipFs,
      fontWeight: chipTokens.fontWeight,
      boxSizing: 'border-box',
      maxWidth: '100%',
      boxShadow: 'none',
      ...getTableChipShapeSx({ density }),
      '& .MuiChip-label': {
        display: 'block',
        fontSize: chipFs,
        fontWeight: chipTokens.fontWeight,
        textTransform: chipTokens.textTransform,
        letterSpacing: chipTokens.letterSpacing,
        minWidth: 0,
        maxWidth: '100%',
        overflow: 'hidden',
      },
    },
    [`${tableBodyCell} .MuiChip-root.MuiChip-clickable`]: {
      margin: 0,
      verticalAlign: 'middle',
      fontSize: chipFs,
      fontWeight: chipTokens.fontWeight,
      boxSizing: 'border-box',
      maxWidth: '100%',
      boxShadow: 'none',
      ...getTableChipShapeSx({ density, interactive: true }),
      '& .MuiChip-label': {
        fontSize: chipFs,
        fontWeight: chipTokens.fontWeight,
        textTransform: chipTokens.textTransform,
        letterSpacing: chipTokens.letterSpacing,
        minWidth: 0,
        maxWidth: '100%',
        overflow: 'hidden',
      },
    },
    [`${tableBodyCell} .corporate-table-tag`]: (() => {
      const tag = getTableChipAppearance('neutral');
      const tagPadX = small ? chipTokens.labelPaddingXSmall : chipTokens.labelPaddingX;
      return {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        height: chipH,
        maxHeight: chipH,
        minHeight: chipH,
        margin: 0,
        paddingLeft: tagPadX,
        paddingRight: tagPadX,
        paddingTop: chipTokens.labelPaddingY,
        paddingBottom: chipTokens.labelPaddingY,
        borderRadius: chipTokens.borderRadius,
        fontSize: chipFs,
        fontWeight: chipTokens.fontWeight,
        lineHeight: 1,
        whiteSpace: 'nowrap',
        verticalAlign: 'middle',
        boxSizing: 'border-box',
        boxShadow: 'none',
        backgroundColor: tag.backgroundColor,
        color: tag.color,
        border: tag.border,
      };
    })(),
    [`${tableBodyCell} .MuiIconButton-root`]: {
      padding: small ? 0.25 : 0.5,
    },
    [`${tableHeadCell} .corporate-table-actions`]: {
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 0,
      maxWidth: '100%',
      flexWrap: 'nowrap',
      verticalAlign: 'middle',
    },
    [`${tableBodyCell} .MuiCheckbox-root`]: {
      padding: small ? 0.25 : 0.5,
    },
    [`${tableBodyCell} > .MuiBox-root, ${tableBodyCell} .MuiBox-root`]: {
      display: 'inline-flex',
      alignItems: 'center',
      gap: 0.5,
      maxWidth: '100%',
      flexWrap: 'nowrap',
    },
    [`${tableBodyCell} .corporate-table-actions`]: {
      display: 'inline-flex',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 0,
      maxWidth: '100%',
      flexWrap: 'nowrap',
      verticalAlign: 'middle',
    },
    [`${tableBodyRow}:nth-of-type(even) > .MuiTableCell-root:not(.${CORPORATE_TABLE_DETAIL_PANEL_CLASS})`]: {
      backgroundColor: tableTokens.zebraRowBackground,
    },
    [`${tableBodyRow}:hover > .MuiTableCell-root:not(.${CORPORATE_TABLE_DETAIL_PANEL_CLASS})`]: {
      backgroundColor: (theme) =>
        theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.08)' : 'rgba(255, 255, 255, 0.04)',
    },
    [`${tableBodyRow} > .MuiTableCell-root:not(.${CORPORATE_TABLE_DETAIL_PANEL_CLASS})`]: {
      transition: 'background-color 150ms ease',
    },
  };
}

/** @deprecated Usar `density="small"` en CorporateTable. */
export const corporateTableBodyCompactSx: SxProps<Theme> = getCorporateTableDensitySx('small');
