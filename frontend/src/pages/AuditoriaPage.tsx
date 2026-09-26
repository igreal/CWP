import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Box, TableCell, TableRow, ToggleButton, ToggleButtonGroup } from '@mui/material';
import ManageSearchIcon from '@mui/icons-material/ManageSearch';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import {
  PageHeader,
  PageShell,
  PageContentSection,
  PageToolbar,
  CorporateTable,
  CorporateTableChip,
  CorporateToolbarSearchField,
  ClearFiltersButton,
  RefreshButton,
  buildSortColumn,
  SkeletonLoader,
  EmptyState,
  CorporateTableEmptyCell,
} from '../components/ui';
import { apiService } from '../services/api';
import { AuditEvent } from '../types/inbox';
import { useClientTablePagination } from '../hooks/useClientTablePagination';
import { useTableSort } from '../hooks/useTableSort';
import { pageContentFlexAreaSx } from '../theme/surfaceStyles';
import { colors, typeScale } from '../theme/designTokens';
import type { CorporateTableColumn } from '../components/ui/CorporateTableHeader';
import type { TableChipIntent } from '../components/ui/CorporateTableChip';
import {
  AuditViewFilter,
  countChatAuditErrors,
  extractChatErrorCode,
  isChatAuditError,
} from '../utils/auditUtils';

type AuditSortKey = 'correlation_id' | 'actor_label' | 'action' | 'result' | 'time_label';

function resultIntent(result: string): TableChipIntent {
  if (result === 'Rechazado') return 'warning';
  if (result === 'Error') return 'error';
  return 'success';
}

export function AuditoriaPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [allEventsSnapshot, setAllEventsSnapshot] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [viewFilter, setViewFilter] = useState<AuditViewFilter>('all');

  const loadData = useCallback(async (filter: AuditViewFilter) => {
    try {
      setLoading(true);
      setError('');
      if (filter === 'chat_errors') {
        const data = await apiService.listAuditEvents({ limit: 200, chatErrorsOnly: true });
        setEvents(data);
      } else {
        const data = await apiService.listAuditEvents({ limit: 200 });
        setEvents(data);
        setAllEventsSnapshot(data);
      }
    } catch {
      setError('No se pudo cargar la auditoría.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(viewFilter);
  }, [loadData, viewFilter]);

  const chatErrorsCount = useMemo(
    () => countChatAuditErrors(allEventsSnapshot),
    [allEventsSnapshot],
  );

  const hasActiveFilters = Boolean(search.trim()) || viewFilter !== 'all';

  const filteredEvents = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return events;
    return events.filter((ev) =>
      [ev.correlation_id, ev.actor_label, ev.action, ev.detail, ev.result, ev.time_label]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(q),
    );
  }, [events, search]);

  const { orderBy, order, handleSort, sortedItems } = useTableSort<AuditEvent, AuditSortKey>(
    filteredEvents,
    (a, b, key, ord) => {
      const dir = ord === 'asc' ? 1 : -1;
      let cmp = 0;
      switch (key) {
        case 'correlation_id':
          cmp = a.correlation_id.localeCompare(b.correlation_id);
          break;
        case 'actor_label':
          cmp = a.actor_label.localeCompare(b.actor_label);
          break;
        case 'action':
          cmp = a.action.localeCompare(b.action);
          break;
        case 'result':
          cmp = a.result.localeCompare(b.result);
          break;
        case 'time_label':
          cmp = a.time_label.localeCompare(b.time_label);
          break;
        default:
          cmp = 0;
      }
      return cmp * dir;
    },
    { orderBy: 'time_label', order: 'desc' },
  );

  const tablePagination = useClientTablePagination(sortedItems, {
    resetPageOn: [search, orderBy, order, viewFilter],
  });

  const columns = useMemo((): CorporateTableColumn[] => {
    const onSort = (key: string) => handleSort(key as AuditSortKey);
    return [
      buildSortColumn('correlation_id', 'Correlación', orderBy, order, onSort),
      buildSortColumn('actor_label', 'Actor', orderBy, order, onSort),
      buildSortColumn('action', 'Acción', orderBy, order, onSort),
      { id: 'detail', label: 'Detalle' },
      buildSortColumn('result', 'Resultado', orderBy, order, onSort, { align: 'center' }),
      buildSortColumn('time_label', 'Hora', orderBy, order, onSort),
    ];
  }, [handleSort, order, orderBy]);

  const clearFilters = () => {
    setSearch('');
    setViewFilter('all');
  };

  return (
    <PageShell fullHeight>
      <PageHeader
        title="Auditoría"
        subtitle="Trazas de consulta sin PII en claro. Filtra errores del motor conversacional (CHAT_xxx) para diagnosticar fallos de los agentes."
        toolbar={
          <PageToolbar>
            <CorporateToolbarSearchField
              value={search}
              onChange={setSearch}
              placeholder="Buscar eventos…"
            />
            <ClearFiltersButton visible={hasActiveFilters} onClick={clearFilters} />
            <RefreshButton onClick={() => loadData(viewFilter)} disabled={loading} />
          </PageToolbar>
        }
      />

      <ToggleButtonGroup
        size="small"
        value={viewFilter}
        exclusive
        onChange={(_, value: AuditViewFilter | null) => value && setViewFilter(value)}
        sx={{ flexWrap: 'wrap', mb: 2, flexShrink: 0 }}
      >
        <ToggleButton value="all">
          Todo ({allEventsSnapshot.length || events.length})
        </ToggleButton>
        <ToggleButton value="chat_errors">
          Errores de chat ({viewFilter === 'chat_errors' ? events.length : chatErrorsCount})
        </ToggleButton>
      </ToggleButtonGroup>

      {error && <Alert severity="error" sx={{ mb: 2, flexShrink: 0 }}>{error}</Alert>}

      <Box sx={pageContentFlexAreaSx}>
        {loading ? (
          <SkeletonLoader variant="table" count={8} columns={6} />
        ) : (
          <PageContentSection flex>
            <CorporateTable
              fillHeight
              columns={columns}
              pagination={{
                count: tablePagination.count,
                page: tablePagination.page,
                onPageChange: tablePagination.handleChangePage,
                rowsPerPage: tablePagination.rowsPerPage,
                onRowsPerPageChange: tablePagination.handleChangeRowsPerPage,
              }}
            >
              {tablePagination.paginatedItems.length === 0 ? (
                <TableRow>
                  <CorporateTableEmptyCell colSpan={columns.length}>
                    <EmptyState
                      icon={
                        viewFilter === 'chat_errors' ? (
                          <ErrorOutlineIcon sx={{ fontSize: 40 }} />
                        ) : (
                          <ManageSearchIcon sx={{ fontSize: 40 }} />
                        )
                      }
                      title={
                        hasActiveFilters ? 'Sin resultados' : 'Sin eventos de auditoría'
                      }
                      description={
                        viewFilter === 'chat_errors'
                          ? hasActiveFilters
                            ? 'No hay errores de chat que coincidan con la búsqueda.'
                            : 'No hay errores del motor conversacional en el histórico cargado.'
                          : hasActiveFilters
                            ? 'Prueba con otro término o limpia los filtros.'
                            : 'Inicia una consulta en Mi inbox para generar trazas.'
                      }
                      actionLabel={hasActiveFilters ? 'Limpiar filtros' : undefined}
                      onAction={hasActiveFilters ? clearFilters : undefined}
                    />
                  </CorporateTableEmptyCell>
                </TableRow>
              ) : (
                tablePagination.paginatedItems.map((ev) => {
                  const errorCode = extractChatErrorCode(ev.detail);
                  const isChatError = isChatAuditError(ev);
                  return (
                    <TableRow
                      key={ev.id}
                      hover
                      sx={isChatError ? { bgcolor: colors.error.light } : undefined}
                    >
                      <TableCell sx={{ fontFamily: 'monospace', fontSize: typeScale.caption }}>
                        {ev.correlation_id}
                      </TableCell>
                      <TableCell>{ev.actor_label}</TableCell>
                      <TableCell>{ev.action}</TableCell>
                      <TableCell sx={{ color: 'text.secondary' }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                          {errorCode && (
                            <CorporateTableChip label={errorCode} intent="error" />
                          )}
                          <span>{ev.detail}</span>
                        </Box>
                      </TableCell>
                      <TableCell align="center">
                        <CorporateTableChip label={ev.result} intent={resultIntent(ev.result)} />
                      </TableCell>
                      <TableCell
                        sx={{ fontFamily: 'monospace', fontSize: typeScale.caption, color: 'text.secondary' }}
                      >
                        {ev.time_label}
                      </TableCell>
                    </TableRow>
                  );
                })
              )}
            </CorporateTable>
          </PageContentSection>
        )}
      </Box>
    </PageShell>
  );
}
