/**
 * Cabeceras de CorporateTable: texto unificado, ordenación y filtro por columna.
 */

import React from 'react';
import {
  TableCell,
  TableRow,
  TableSortLabel,
  IconButton,
  Badge,
  Box,
  type TableCellProps,
} from '@mui/material';
import FilterListIcon from '@mui/icons-material/FilterList';
import { table as tableTokens } from '../../theme/designTokens';
import {
  getCorporateTableHeaderCellSx,
  type CorporateTableDensity,
} from './corporateTableStyles';
import { getTableColumnCellSx } from './tableColumnUtils';
import { getTruncatedTooltipTitle, TruncatedTooltip } from './TruncatedTooltip';

export interface CorporateTableColumnSort {
  active: boolean;
  direction: 'asc' | 'desc';
  onSort: () => void;
}

export interface CorporateTableColumnFilter {
  /** Número de filtros activos (badge). */
  activeCount?: number;
  /** Resalta el botón de filtro. */
  active?: boolean;
  buttonId?: string;
  onOpen: (event: React.MouseEvent<HTMLElement>) => void;
}

export interface CorporateTableColumn {
  id: string;
  label: React.ReactNode;
  align?: TableCellProps['align'];
  width?: string | number;
  /** Cabecera totalmente personalizada (ignora label/sort/filter). */
  header?: React.ReactNode;
  sort?: CorporateTableColumnSort;
  filter?: CorporateTableColumnFilter;
}

export interface CorporateTableHeaderCellProps extends TableCellProps {
  children: React.ReactNode;
  density?: CorporateTableDensity;
  fixedLayout?: boolean;
}

/** Celda de cabecera con estilo corporativo unificado. */
export const CorporateTableHeaderCell: React.FC<CorporateTableHeaderCellProps> = ({
  children,
  sx,
  align = 'left',
  density = 'default',
  fixedLayout = false,
  ...rest
}) => (
  <TableCell
    component="th"
    scope="col"
    align={align}
    sx={[
      getCorporateTableHeaderCellSx(density, { fixedLayout }),
      ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
    ]}
    {...rest}
  >
    {children}
  </TableCell>
);

interface HeaderContentProps {
  label: React.ReactNode;
  sort?: CorporateTableColumnSort;
  filter?: CorporateTableColumnFilter;
  density?: CorporateTableDensity;
}

const tableSortLabelSx = {
  color: 'primary.main',
  '&:hover': { color: 'primary.main' },
  '&.Mui-active': {
    color: 'primary.main',
  },
  '& .MuiTableSortLabel-icon': {
    color: 'primary.main',
  },
  '&.Mui-active .MuiTableSortLabel-icon': {
    color: 'primary.main',
    opacity: 1,
  },
} as const;

const CorporateTableHeaderContent: React.FC<HeaderContentProps> = ({
  label,
  sort,
  filter,
  density = 'default',
}) => {
  const compact = density === 'small';
  const tooltipTitle = getTruncatedTooltipTitle(label);
  const labelNode = sort ? (
    <TableSortLabel
      active={sort.active}
      direction={sort.direction}
      onClick={sort.onSort}
      hideSortIcon={false}
      sx={tableSortLabelSx}
    >
      {label}
    </TableSortLabel>
  ) : (
    label
  );

  const truncatedLabel = (
    <TruncatedTooltip title={tooltipTitle}>
      {labelNode}
    </TruncatedTooltip>
  );

  if (!filter) {
    return truncatedLabel;
  }

  const filterActive = filter.active ?? (filter.activeCount ?? 0) > 0;

  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, minWidth: 0, maxWidth: '100%' }}>
      <Box sx={{ minWidth: 0, maxWidth: '100%', overflow: 'hidden' }}>{truncatedLabel}</Box>
      <Badge
        badgeContent={filter.activeCount && filter.activeCount > 0 ? filter.activeCount : undefined}
        color="primary"
        sx={{
          '& .MuiBadge-badge': {
            fontSize: tableTokens.metaFontSizeSmall,
            minWidth: compact ? 14 : 16,
            height: compact ? 14 : 16,
            px: 0.5,
          },
        }}
      >
        <IconButton
          size="small"
          id={filter.buttonId}
          aria-label="Filtrar columna"
          aria-haspopup="true"
          aria-expanded={filterActive ? 'true' : undefined}
          onMouseDown={(e) => {
            e.stopPropagation();
            e.preventDefault();
            filter.onOpen(e);
          }}
          sx={{
            p: compact ? 0.25 : 0.5,
            color: filterActive ? 'primary.main' : 'action.active',
          }}
        >
          <FilterListIcon fontSize="small" />
        </IconButton>
      </Badge>
    </Box>
  );
};

export function renderCorporateTableHeaderRow(
  columns: CorporateTableColumn[],
  density: CorporateTableDensity = 'default',
  options?: { fixedLayout?: boolean },
): React.ReactNode {
  const fixedLayout = options?.fixedLayout ?? false;
  return (
    <TableRow>
      {columns.map((col) => (
        <CorporateTableHeaderCell
          key={col.id}
          align={col.align}
          density={density}
          fixedLayout={fixedLayout}
          sx={getTableColumnCellSx(col.width)}
        >
          {col.header ?? (
            <CorporateTableHeaderContent
              label={col.label}
              sort={col.sort}
              filter={col.filter}
              density={density}
            />
          )}
        </CorporateTableHeaderCell>
      ))}
    </TableRow>
  );
}
