/**
 * Aplica `title` nativo en celdas truncadas que no llevan TruncatedTooltip explícito.
 */

import { useCallback, useLayoutEffect, type DependencyList, type RefObject } from 'react';
import { CORPORATE_TABLE_DETAIL_PANEL_CLASS, CORPORATE_TABLE_EMPTY_CLASS, CORPORATE_TABLE_MULTILINE_CLASS } from './CorporateTableCells';

const INTERACTIVE_SELECTOR =
  '.corporate-table-actions, .MuiIconButton-root, button, a[href], input, textarea, select, .MuiCheckbox-root';

const BODY_CELL_SELECTOR = [
  `.MuiTableBody-root > .MuiTableRow-root:not(.${CORPORATE_TABLE_MULTILINE_CLASS}) > .MuiTableCell-root`,
  `:not(.${CORPORATE_TABLE_EMPTY_CLASS})`,
  `:not(.${CORPORATE_TABLE_DETAIL_PANEL_CLASS})`,
].join('');

function getCellTooltipText(cell: HTMLTableCellElement): string {
  const chipLabel = cell.querySelector<HTMLElement>('.MuiChip-label');
  const source = chipLabel ?? cell;
  return source.textContent?.trim() ?? '';
}

function isOverflowing(element: HTMLElement): boolean {
  return element.scrollWidth > element.clientWidth + 1;
}

function shouldSkipCell(cell: HTMLTableCellElement): boolean {
  if (cell.querySelector(INTERACTIVE_SELECTOR)) return true;
  if (cell.querySelector('[data-truncated-tooltip]')) return true;
  return false;
}

export function useCorporateTableOverflowTooltips(
  tableRef: RefObject<HTMLTableElement | null>,
  deps: DependencyList,
): void {
  const apply = useCallback(() => {
    const table = tableRef.current;
    if (!table) return;

    table.querySelectorAll<HTMLTableCellElement>(BODY_CELL_SELECTOR).forEach((cell) => {
      if (shouldSkipCell(cell)) {
        cell.removeAttribute('title');
        return;
      }

      const chipLabel = cell.querySelector<HTMLElement>('.MuiChip-label');
      const measureTarget = chipLabel ?? cell;
      const text = getCellTooltipText(cell);

      if (text && isOverflowing(measureTarget)) {
        cell.setAttribute('title', text);
      } else {
        cell.removeAttribute('title');
      }
    });
  }, [tableRef]);

  useLayoutEffect(() => {
    apply();
  }, [apply, ...deps]);

  useLayoutEffect(() => {
    const table = tableRef.current;
    if (!table || typeof ResizeObserver === 'undefined') return undefined;

    const observer = new ResizeObserver(apply);
    observer.observe(table);
    return () => observer.disconnect();
  }, [apply, tableRef]);
}
