import { useEffect, useMemo, useState } from 'react';

export const DEFAULT_TABLE_ROWS_PER_PAGE = 20;
export const DEFAULT_TABLE_ROWS_PER_PAGE_OPTIONS = [10, 20, 50, 100] as const;

export interface UseClientTablePaginationOptions {
  initialPage?: number;
  initialRowsPerPage?: number;
  resetPageOn?: unknown;
}

export function useClientTablePagination<T>(
  items: readonly T[],
  options?: UseClientTablePaginationOptions
) {
  const [page, setPage] = useState(options?.initialPage ?? 0);
  const [rowsPerPage, setRowsPerPage] = useState(
    options?.initialRowsPerPage ?? DEFAULT_TABLE_ROWS_PER_PAGE
  );

  useEffect(() => {
    setPage(0);
  }, [options?.resetPageOn]);

  const count = items.length;
  const maxPage = Math.max(0, Math.ceil(count / rowsPerPage) - 1);

  useEffect(() => {
    if (page > maxPage) {
      setPage(maxPage);
    }
  }, [page, maxPage]);

  const paginatedItems = useMemo(() => {
    const start = page * rowsPerPage;
    return items.slice(start, start + rowsPerPage);
  }, [items, page, rowsPerPage]);

  const handleChangePage = (_: unknown, newPage: number) => {
    setPage(newPage);
  };

  const handleChangeRowsPerPage = (event: React.ChangeEvent<HTMLInputElement>) => {
    setRowsPerPage(parseInt(event.target.value, 10));
    setPage(0);
  };

  return {
    page,
    rowsPerPage,
    count,
    paginatedItems,
    handleChangePage,
    handleChangeRowsPerPage,
    setPage,
    setRowsPerPage,
  };
}
