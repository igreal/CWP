/**
 * Tabla corporativa estándar — usar en toda la plataforma.
 * Cabecera: texto naranja corporativo sobre fondo claro.
 * Columnas: `columns` con ordenación/filtro opcionales por cabecera.
 * Densidad: `default` (filas 48px) | `small` (36px, subtablas/anidadas).
 * Paginación: integrada; con `fillHeight` el cuerpo hace scroll, cabecera fija y paginación visible abajo.
 */

import React, { useRef } from 'react';
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  TableProps,
  TableContainerProps,
  Box,
  type SxProps,
  type Theme,
} from '@mui/material';
import { styled } from '@mui/material/styles';
import { CARD_RADIUS_PX } from '../../theme/surfaceStyles';
import { overlay, table as tableTokens } from '../../theme/designTokens';
import {
  CorporateTablePagination,
  type CorporateTablePaginationProps,
} from './CorporateTablePagination';
import {
  type CorporateTableColumn,
  CorporateTableHeaderCell,
  renderCorporateTableHeaderRow,
} from './CorporateTableHeader';
import {
  getCorporateTableDensitySx,
  type CorporateTableDensity,
} from './corporateTableStyles';
import { applyTableColumnWidths } from './tableColumnUtils';
import { enhanceCorporateTableBodyChildren } from './corporateTableBodyEnhancer';
import { useCorporateTableOverflowTooltips } from './useCorporateTableOverflowTooltips';

export type { CorporateTableDensity };

export interface CorporateTableProps {
  children: React.ReactNode;

  /**
   * Definición declarativa de columnas (preferido): label, ordenación y filtro en cabecera.
   */
  columns?: CorporateTableColumn[];

  /** Cabeceras simples (texto o nodos). Ignorado si hay `columns` o `customHeader`. */
  headers?: React.ReactNode[];

  /** Fila de cabecera personalizada. Ignorado si hay `columns`. */
  customHeader?: React.ReactNode;

  columnAligns?: ('left' | 'center' | 'right')[];
  columnWidths?: string[];

  pagination?: CorporateTablePaginationProps;

  /**
   * Ocupa el alto del contenedor padre: scroll en el cuerpo, paginación fija abajo.
   * Por defecto `true` cuando hay `pagination`.
   */
  fillHeight?: boolean;

  /**
   * `default`: filas estándar (48px).
   * `small`: tablas densas o `variant="embedded"` (36px).
   */
  density?: CorporateTableDensity;

  /** @deprecated */
  gradientHeader?: boolean;

  /** @deprecated */
  zebraStriping?: boolean;

  /** @deprecated */
  hoverRows?: boolean;

  containerProps?: TableContainerProps;
  tableProps?: TableProps;

  /** `default`: marco con borde. `embedded`: sin marco (diálogos, filas expandidas). */
  variant?: 'default' | 'embedded';
}

/** Detecta `maxHeight` u overflow vertical en `containerProps.sx` (objeto o array). */
function containerSxDeclaresVerticalScroll(sx: SxProps<Theme> | undefined): boolean {
  const inspect = (value: unknown): boolean => {
    if (value == null || typeof value !== 'object') return false;
    const obj = value as Record<string, unknown>;
    if (obj.maxHeight != null) return true;
    if (obj.overflow === 'auto' || obj.overflow === 'scroll') return true;
    if (obj.overflowY === 'auto' || obj.overflowY === 'scroll') return true;
    return false;
  };
  if (sx == null) return false;
  if (Array.isArray(sx)) return sx.some(inspect);
  return inspect(sx);
}

interface GradientHeaderRowProps {
  gradientHeader: boolean;
}

const TableSurface = styled(Paper)({
  borderRadius: CARD_RADIUS_PX,
  border: 'none',
  boxShadow: 'none',
  overflow: 'hidden',
  display: 'flex',
  flexDirection: 'column',
  minHeight: 0,
});

const StyledTableContainer = styled(TableContainer)({
  border: 'none',
  borderRadius: 0,
  boxShadow: 'none',
  flex: '1 1 auto',
  minHeight: 0,
  overflow: 'auto',
});

const surfaceBorderSx: SxProps<Theme> = {
  border: (theme) => `1px solid ${theme.palette.divider}`,
  borderRadius: CARD_RADIUS_PX,
};

const GradientHeaderRow = styled(TableRow, {
  shouldForwardProp: (prop) => prop !== 'gradientHeader',
})<GradientHeaderRowProps>(({ theme, gradientHeader }) => ({
  background: gradientHeader ? theme.palette.primary.main : undefined,
}));

const GradientHeaderCell = styled(TableCell, {
  shouldForwardProp: (prop) => prop !== 'gradientHeader' && prop !== 'density',
})<GradientHeaderRowProps & { density?: CorporateTableDensity }>(({ theme, gradientHeader, density = 'default' }) => {
  const small = density === 'small';
  const rowH = small ? tableTokens.headerRowHeightSmall : tableTokens.headerRowHeight;
  const cellPad = small ? tableTokens.cellPaddingSmall : tableTokens.cellPadding;
  const headerFont = small ? tableTokens.headerFontSizeSmall : tableTokens.headerFontSize;

  return {
    color: gradientHeader ? theme.palette.primary.contrastText : theme.palette.primary.main,
    fontWeight: 600,
    fontSize: headerFont,
    padding: cellPad,
    height: rowH,
    maxHeight: rowH,
    minHeight: rowH,
    boxSizing: 'border-box',
    verticalAlign: 'middle',
    borderBottom: gradientHeader
      ? `2px solid ${overlay(0.35)}`
      : tableTokens.headerBorderBottom,
    backgroundColor: gradientHeader ? theme.palette.primary.main : tableTokens.headerBackground,
  };
});

export const CorporateTable: React.FC<CorporateTableProps> = ({
  children,
  columns,
  headers,
  customHeader,
  columnAligns,
  columnWidths,
  pagination,
  fillHeight: fillHeightProp,
  density: densityProp,
  gradientHeader = false,
  containerProps,
  tableProps,
  variant = 'default',
}) => {
  const tableRef = useRef<HTMLTableElement>(null);
  const isEmbedded = variant === 'embedded';
  const density: CorporateTableDensity =
    densityProp ?? (isEmbedded ? 'small' : 'default');
  const fillHeight = fillHeightProp ?? !!pagination;
  const enhancedBodyChildren = enhanceCorporateTableBodyChildren(children);

  const normalizedColumns = columns?.length ? applyTableColumnWidths(columns) : undefined;

  useCorporateTableOverflowTooltips(tableRef, [enhancedBodyChildren, normalizedColumns, density]);

  const resolvedWidths =
    columnWidths ??
    (normalizedColumns?.every((c) => c.width != null)
      ? normalizedColumns.map((c) => String(c.width))
      : undefined);

  const tableLayout: 'auto' | 'fixed' = resolvedWidths?.length ? 'fixed' : 'auto';

  const containerSx = containerProps?.sx;
  const containerScrollBounded = containerSxDeclaresVerticalScroll(containerSx);

  const mergedContainerProps: TableContainerProps = {
    ...containerProps,
    component: 'div',
    sx: [
      fillHeight
        ? { flex: 1, minHeight: 0, overflow: 'auto' }
        : containerScrollBounded
          ? { overflow: 'auto' }
          : null,
      ...(Array.isArray(containerSx) ? containerSx : containerSx ? [containerSx] : []),
    ],
  };

  const stickyHeader =
    tableProps?.stickyHeader !== undefined
      ? tableProps.stickyHeader
      : fillHeight || containerScrollBounded;

  const renderHeader = () => {
    if (normalizedColumns?.length) {
      return renderCorporateTableHeaderRow(normalizedColumns, density, {
        fixedLayout: tableLayout === 'fixed',
      });
    }
    if (customHeader) {
      return customHeader;
    }
    if (!headers?.length) {
      return null;
    }
    if (gradientHeader) {
      return (
        <GradientHeaderRow gradientHeader>
          {headers.map((header, index) => (
            <GradientHeaderCell
              key={index}
              component="th"
              scope="col"
              align={columnAligns?.[index] ?? 'left'}
              gradientHeader
              density={density}
            >
              {header}
            </GradientHeaderCell>
          ))}
        </GradientHeaderRow>
      );
    }
    return (
      <TableRow>
        {headers.map((header, index) => (
          <CorporateTableHeaderCell key={index} align={columnAligns?.[index] ?? 'left'} density={density}>
            {header}
          </CorporateTableHeaderCell>
        ))}
      </TableRow>
    );
  };

  const tableMarkup = (
    <StyledTableContainer {...mergedContainerProps}>
      <Table
        {...tableProps}
        stickyHeader={stickyHeader}
        ref={tableRef}
        className={[
          'corporate-table',
          density === 'small' ? 'corporate-table--density-small' : 'corporate-table--density-default',
          tableProps?.className,
        ]
          .filter(Boolean)
          .join(' ')}
        size={density === 'small' ? 'small' : 'medium'}
        sx={[
          getCorporateTableDensitySx(density, { tableLayout }),
          isEmbedded && resolvedWidths?.length ? { width: '100%' } : null,
          ...(Array.isArray(tableProps?.sx)
            ? tableProps.sx
            : tableProps?.sx
              ? [tableProps.sx]
              : []),
        ]}
      >
        {resolvedWidths?.length ? (
          <colgroup>
            {resolvedWidths.map((width, index) => (
              <col key={index} style={{ width }} />
            ))}
          </colgroup>
        ) : null}
        <TableHead>{renderHeader()}</TableHead>
        <TableBody>{enhancedBodyChildren}</TableBody>
      </Table>
    </StyledTableContainer>
  );

  const paginationBlock = pagination ? (
    <Box sx={{ flexShrink: 0, width: '100%' }}>
      <CorporateTablePagination {...pagination} />
    </Box>
  ) : null;

  const surfaceLayoutSx: SxProps<Theme> = fillHeight
    ? { flex: 1, minHeight: 0, height: '100%', display: 'flex', flexDirection: 'column' }
    : { display: 'flex', flexDirection: 'column' };

  if (isEmbedded) {
    return (
      <Box
        sx={[
          { display: 'flex', flexDirection: 'column', minHeight: 0 },
          fillHeight ? { flex: 1, height: '100%' } : null,
        ]}
      >
        {tableMarkup}
        {paginationBlock}
      </Box>
    );
  }

  return (
    <TableSurface sx={[surfaceBorderSx, surfaceLayoutSx]}>
      {tableMarkup}
      {paginationBlock}
    </TableSurface>
  );
};
