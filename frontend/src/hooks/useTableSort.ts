import { useCallback, useMemo, useState } from 'react';

export type SortOrder = 'asc' | 'desc';

export function useTableSort<T, K extends string>(
  items: readonly T[],
  compare: (a: T, b: T, orderBy: K, order: SortOrder) => number,
  initial: { orderBy: K; order: SortOrder }
) {
  const [orderBy, setOrderBy] = useState<K>(initial.orderBy);
  const [order, setOrder] = useState<SortOrder>(initial.order);

  const handleSort = useCallback(
    (key: K) => {
      if (orderBy === key) {
        setOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
      } else {
        setOrderBy(key);
        setOrder('asc');
      }
    },
    [orderBy]
  );

  const sortedItems = useMemo(() => {
    const copy = [...items];
    copy.sort((a, b) => compare(a, b, orderBy, order));
    return copy;
  }, [items, orderBy, order, compare]);

  return { orderBy, order, handleSort, sortedItems };
}
