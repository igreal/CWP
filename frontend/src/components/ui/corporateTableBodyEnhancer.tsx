/**
 * Envuelve celdas de texto plano con TruncatedTooltip en el cuerpo de CorporateTable.
 */

import React from 'react';
import { TableCell, TableRow } from '@mui/material';
import { CorporateTableActionsCell } from './CorporateTableActions';
import {
  CORPORATE_TABLE_DETAIL_PANEL_CLASS,
  CORPORATE_TABLE_EMPTY_CLASS,
  CORPORATE_TABLE_MULTILINE_CLASS,
} from './CorporateTableCells';
import { TruncatedTooltip } from './TruncatedTooltip';

function isPlainTextChild(children: React.ReactNode): children is string | number {
  return typeof children === 'string' || typeof children === 'number';
}

function enhanceTableCell(cell: React.ReactNode): React.ReactNode {
  if (!React.isValidElement(cell)) return cell;

  const { className, children } = cell.props as {
    className?: string;
    children?: React.ReactNode;
  };

  if (
    typeof className === 'string' &&
    (className.includes(CORPORATE_TABLE_EMPTY_CLASS) ||
      className.includes(CORPORATE_TABLE_DETAIL_PANEL_CLASS))
  ) {
    return cell;
  }

  if (cell.type === CorporateTableActionsCell) {
    return cell;
  }

  const isDataCell = cell.type === TableCell;
  if (!isDataCell || !isPlainTextChild(children)) {
    return cell;
  }

  const text = String(children);

  return React.cloneElement(
    cell as React.ReactElement<{ children?: React.ReactNode }>,
    {},
    <TruncatedTooltip title={text}>
      {children}
    </TruncatedTooltip>,
  );
}

function enhanceTableRow(row: React.ReactNode): React.ReactNode {
  if (!React.isValidElement(row)) return row;
  if (row.type !== TableRow) return row;

  const { className, children } = row.props as {
    className?: string;
    children?: React.ReactNode;
  };

  if (typeof className === 'string' && className.includes(CORPORATE_TABLE_MULTILINE_CLASS)) {
    return row;
  }

  const enhancedCells = React.Children.map(children, enhanceTableCell);
  return React.cloneElement(row as React.ReactElement<{ children?: React.ReactNode }>, {}, enhancedCells);
}

export function enhanceCorporateTableBodyChildren(children: React.ReactNode): React.ReactNode {
  return React.Children.map(children, enhanceTableRow);
}
