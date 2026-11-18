/**
 * Celdas auxiliares para CorporateTable (vacío, multilínea).
 */

import React from 'react';
import { TableCell, type TableCellProps } from '@mui/material';

/** Fila de mensaje vacío / carga — no usa altura fija de 48px. */
export const CORPORATE_TABLE_EMPTY_CLASS = 'corporate-table-empty';

/** Fila con texto en varias líneas (árbol, descripción secundaria). */
export const CORPORATE_TABLE_MULTILINE_CLASS = 'corporate-table-row-multiline';

/** Celda contenedora de panel expandido (subtabla); sin altura fija de fila. */
export const CORPORATE_TABLE_DETAIL_PANEL_CLASS = 'corporate-table-detail-panel';

export interface CorporateTableEmptyCellProps extends TableCellProps {
  colSpan: number;
  children: React.ReactNode;
}

export function CorporateTableEmptyCell({
  colSpan,
  children,
  align = 'center',
  ...rest
}: CorporateTableEmptyCellProps) {
  return (
    <TableCell
      colSpan={colSpan}
      align={align}
      className={CORPORATE_TABLE_EMPTY_CLASS}
      {...rest}
    >
      {children}
    </TableCell>
  );
}
