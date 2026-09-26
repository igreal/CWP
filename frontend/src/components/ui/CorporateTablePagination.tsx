/**
 * Paginación estándar para tablas de la plataforma (MUI TablePagination + i18n).
 */

import React from 'react';
import { TablePagination, TablePaginationProps } from '@mui/material';
import { useTranslation } from '../../i18n/useTranslation';
import { DEFAULT_TABLE_ROWS_PER_PAGE_OPTIONS } from '../../hooks/useClientTablePagination';

export interface CorporateTablePaginationProps
  extends Omit<TablePaginationProps, 'component' | 'rowsPerPageOptions'> {
  rowsPerPageOptions?: number[];
  /** Si true, no muestra el control cuando cabe todo en una página. */
  hideWhenSinglePage?: boolean;
}

export const CorporateTablePagination: React.FC<CorporateTablePaginationProps> = ({
  rowsPerPageOptions = [...DEFAULT_TABLE_ROWS_PER_PAGE_OPTIONS],
  hideWhenSinglePage = false,
  count,
  rowsPerPage,
  sx,
  labelRowsPerPage,
  labelDisplayedRows,
  ...rest
}) => {
  const { t } = useTranslation();

  if (hideWhenSinglePage && count <= rowsPerPage) {
    return null;
  }

  return (
    <TablePagination
      component="div"
      count={count}
      rowsPerPage={rowsPerPage}
      rowsPerPageOptions={rowsPerPageOptions}
      labelRowsPerPage={labelRowsPerPage ?? t('common.perPage')}
      labelDisplayedRows={
        labelDisplayedRows ??
        (({ from, to, count: total }) =>
          t('common.tablePaginationRange', { from, to, count: total }))
      }
      sx={[
        { borderTop: 1, borderColor: 'divider', flexShrink: 0 },
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
      {...rest}
    />
  );
};
