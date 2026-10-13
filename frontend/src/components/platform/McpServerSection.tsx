import { memo, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Checkbox,
  Collapse,
  FormControl,
  FormHelperText,
  IconButton,
  ListItemText,
  MenuItem,
  Select,
  Switch,
  TableCell,
  TableRow,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import NetworkCheckIcon from '@mui/icons-material/NetworkCheck';
import SyncIcon from '@mui/icons-material/Sync';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import { McpPingResult, McpServer, McpTool } from '../../types/platform';
import {
  PageContentSection,
  CorporateTable,
  CorporateTableChip,
  CorporateButton,
  CorporateTableRowMenu,
  CORPORATE_TABLE_MULTILINE_CLASS,
} from '../ui';
import { CorporateConfirmDialog } from '../ui/dialog';
import { StatusChip } from '../StatusChip';
import { useClientTablePagination } from '../../hooks/useClientTablePagination';
import {
  GOVERNANCE_OPTIONS,
  GOVERNANCE_QUESTION,
  GOVERNANCE_READ,
  GOVERNANCE_SELECT_UNCLASSIFIED,
  countGovernance,
  governanceFromSelect,
  governanceLabel,
  governanceSelectValue,
  isUnclassifiedGovernance,
  suggestToolGovernance,
  unclassifiedToolCount,
} from '../../constants/mcpGovernance';
import { governanceIntent } from '../../utils/platformStatusUtils';

import { typeScale } from '../../theme/designTokens';

function healthIntent(result?: McpPingResult): 'success' | 'error' | 'neutral' | 'warning' {
  if (!result) return 'neutral';
  return result.ok ? 'success' : 'error';
}

function healthLabel(result?: McpPingResult): string {
  if (!result) return 'Sin comprobar';
  if (result.ok) return `OK · ${result.tools?.length ?? 0} tools`;
  return 'Error';
}

function serverToolCount(server: McpServer): number {
  return server.tools.length;
}

function serverUnclassifiedCount(server: McpServer): number {
  return unclassifiedToolCount(server.tools);
}

function formatGovernanceCounts(counts: Record<string, number>): string {
  return Object.entries(counts)
    .map(([key, n]) => `${n} ${governanceLabel(key === GOVERNANCE_SELECT_UNCLASSIFIED ? '' : key)}`)
    .join(', ');
}

interface McpToolRowProps {
  server: McpServer;
  tool: McpTool;
  canEdit: boolean;
  selected: boolean;
  onToggleSelect: (slug: string) => void;
  onClassify: (server: McpServer, tool: McpTool, governance: string) => void;
}

const McpToolRow = memo(function McpToolRow({
  server,
  tool,
  canEdit,
  selected,
  onToggleSelect,
  onClassify,
}: McpToolRowProps) {
  const suggested = suggestToolGovernance(tool.name, tool.description);
  const unclassified = isUnclassifiedGovernance(tool.governance);

  return (
    <TableRow hover className={CORPORATE_TABLE_MULTILINE_CLASS}>
      {canEdit ? (
        <TableCell padding="checkbox" sx={{ verticalAlign: 'top' }}>
          <Checkbox
            size="small"
            checked={selected}
            onChange={() => onToggleSelect(tool.slug)}
            inputProps={{ 'aria-label': `Seleccionar ${tool.name}` }}
          />
        </TableCell>
      ) : null}
      <TableCell sx={{ fontFamily: 'monospace', fontSize: typeScale.caption, verticalAlign: 'top' }}>{tool.name}</TableCell>
      <TableCell sx={{ verticalAlign: 'top' }}>{tool.description || '—'}</TableCell>
      <TableCell align="center" sx={{ verticalAlign: 'top' }}>
        {canEdit ? (
          <FormControl size="small" sx={{ minWidth: 168, maxWidth: '100%' }}>
            <Select
              value={governanceSelectValue(tool.governance)}
              onChange={(e) => onClassify(server, tool, governanceFromSelect(e.target.value))}
              renderValue={(v) => (
                <CorporateTableChip
                  label={governanceLabel(governanceFromSelect(String(v)))}
                  intent={governanceIntent(governanceFromSelect(String(v)))}
                />
              )}
              sx={{
                '& .MuiSelect-select': { py: 0.5, display: 'flex', alignItems: 'center' },
              }}
            >
              {GOVERNANCE_OPTIONS.map((opt) => (
                <MenuItem key={opt.value || 'unclassified'} value={opt.value} sx={{ alignItems: 'flex-start' }}>
                  <ListItemText
                    primary={opt.label}
                    secondary={opt.hint}
                    primaryTypographyProps={{ fontSize: typeScale.body }}
                    secondaryTypographyProps={{ fontSize: typeScale.micro, sx: { whiteSpace: 'normal', maxWidth: 320 } }}
                  />
                </MenuItem>
              ))}
            </Select>
            <FormHelperText sx={{ mx: 0, mt: 0.5, whiteSpace: 'normal' }}>
              {unclassified ? `Sugerida: ${governanceLabel(suggested)}` : GOVERNANCE_QUESTION}
            </FormHelperText>
          </FormControl>
        ) : (
          <CorporateTableChip
            label={governanceLabel(tool.governance)}
            intent={governanceIntent(tool.governance)}
          />
        )}
      </TableCell>
    </TableRow>
  );
});

type ToolFilter = 'all' | 'unclassified';

type PendingBulk =
  | { kind: 'uniform'; items: Array<{ slug: string; governance: string }>; label: string }
  | { kind: 'suggestions'; items: Array<{ slug: string; governance: string }>; label: string };

export interface McpServerSectionProps {
  server: McpServer;
  canEdit: boolean;
  search: string;
  ping?: McpPingResult;
  busy?: string;
  defaultExpanded?: boolean;
  onPing: (server: McpServer) => void;
  onDiscover: (server: McpServer) => void;
  onToggle: (server: McpServer, enabled: boolean) => void;
  onEdit: (server: McpServer) => void;
  onDelete: (server: McpServer) => void;
  onClassify: (server: McpServer, tool: McpTool, governance: string) => void;
  onClassifyMany: (
    server: McpServer,
    items: Array<{ slug: string; governance: string }>,
  ) => Promise<boolean>;
}

export function McpServerSection({
  server,
  canEdit,
  search,
  ping,
  busy,
  defaultExpanded = false,
  onPing,
  onDiscover,
  onToggle,
  onEdit,
  onDelete,
  onClassify,
  onClassifyMany,
}: McpServerSectionProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [toolFilter, setToolFilter] = useState<ToolFilter>(
    serverUnclassifiedCount(server) > 0 ? 'unclassified' : 'all',
  );
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkGovernance, setBulkGovernance] = useState(GOVERNANCE_READ);
  const [pendingBulk, setPendingBulk] = useState<PendingBulk | null>(null);
  const [bulkSaving, setBulkSaving] = useState(false);

  useEffect(() => {
    if (defaultExpanded) setExpanded(true);
  }, [defaultExpanded]);

  const tools = server.tools;
  const unclassifiedTools = useMemo(
    () => tools.filter((t) => isUnclassifiedGovernance(t.governance)),
    [tools],
  );

  const filteredTools = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tools.filter((t) => {
      if (toolFilter === 'unclassified' && !isUnclassifiedGovernance(t.governance)) return false;
      if (!q) return true;
      return t.name.toLowerCase().includes(q) || (t.description || '').toLowerCase().includes(q);
    });
  }, [search, toolFilter, tools]);

  const tablePagination = useClientTablePagination(filteredTools, {
    resetPageOn: `${server.slug}:${search}:${toolFilter}:${filteredTools.length}`,
    initialRowsPerPage: 25,
  });

  const filteredSlugs = useMemo(() => filteredTools.map((t) => t.slug), [filteredTools]);
  const selectedOnPage = tablePagination.paginatedItems.filter((t) => selected.has(t.slug)).length;
  const allFilteredSelected = filteredSlugs.length > 0 && filteredSlugs.every((slug) => selected.has(slug));
  const someFilteredSelected = filteredSlugs.some((slug) => selected.has(slug));

  const toggleSelect = (slug: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(slug)) next.delete(slug);
      else next.add(slug);
      return next;
    });
  };

  const toggleSelectFiltered = () => {
    setSelected((prev) => {
      if (allFilteredSelected) {
        const next = new Set(prev);
        filteredSlugs.forEach((slug) => next.delete(slug));
        return next;
      }
      return new Set([...prev, ...filteredSlugs]);
    });
  };

  const suggestionTargets = useMemo(() => {
    const pool = selected.size > 0
      ? unclassifiedTools.filter((t) => selected.has(t.slug))
      : unclassifiedTools;
    return pool
      .map((t) => ({
        slug: t.slug,
        governance: suggestToolGovernance(t.name, t.description),
      }))
      .filter((item) => !isUnclassifiedGovernance(item.governance));
  }, [selected, unclassifiedTools]);

  const unclassified = serverUnclassifiedCount(server);
  const toolCount = serverToolCount(server);
  const colSpan = canEdit ? 4 : 3;

  const confirmUniform = () => {
    const slugs = filteredTools.filter((t) => selected.has(t.slug)).map((t) => t.slug);
    if (!slugs.length) return;
    setPendingBulk({
      kind: 'uniform',
      items: slugs.map((slug) => ({ slug, governance: bulkGovernance })),
      label: `${slugs.length} tools como ${governanceLabel(bulkGovernance)}`,
    });
  };

  const confirmSuggestions = () => {
    if (!suggestionTargets.length) return;
    const counts = countGovernance(suggestionTargets.map((i) => i.governance));
    setPendingBulk({
      kind: 'suggestions',
      items: suggestionTargets,
      label: formatGovernanceCounts(counts),
    });
  };

  const applyPending = async () => {
    if (!pendingBulk) return;
    setBulkSaving(true);
    try {
      const ok = await onClassifyMany(server, pendingBulk.items);
      if (ok) {
        setSelected(new Set());
        setPendingBulk(null);
      }
    } finally {
      setBulkSaving(false);
    }
  };

  const endpoint = `${server.tls ? 'https' : 'http'}://${server.host}:${server.port}${server.path ?? ''}`;

  return (
    <PageContentSection
      flex={false}
      sx={{
        mb: 0,
        '& .MuiCardContent-root': {
          px: 1.5,
          py: 0.75,
          '&:last-child': { pb: expanded ? 1.5 : 0.75 },
        },
      }}
    >
      {/* Fila compacta: un conector = una línea. Clic en la fila despliega las tools. */}
      <Box
        onClick={() => setExpanded((prev) => !prev)}
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1,
          minHeight: 36,
          cursor: 'pointer',
          minWidth: 0,
        }}
      >
        <IconButton
          size="small"
          aria-expanded={expanded}
          aria-label={expanded ? 'Ocultar tools' : 'Ver tools'}
          sx={{
            p: 0.25,
            transform: expanded ? 'rotate(0deg)' : 'rotate(-90deg)',
            transition: 'transform 0.2s',
          }}
        >
          <ExpandMoreIcon fontSize="small" />
        </IconButton>
        <Typography
          noWrap
          sx={{ fontWeight: 600, fontSize: typeScale.body, flexShrink: 0, maxWidth: 260 }}
        >
          {server.name}
        </Typography>
        <Typography
          noWrap
          sx={{ fontSize: typeScale.caption, color: 'text.secondary', minWidth: 0, flex: '0 1 auto' }}
          title={server.domain || server.slug}
        >
          {server.domain || server.slug}
        </Typography>
        <Typography
          noWrap
          title={`${endpoint} · ${server.last_sync || 'nunca sincronizado'}`}
          sx={{
            display: { xs: 'none', lg: 'block' },
            fontSize: typeScale.micro,
            fontFamily: 'monospace',
            color: 'text.disabled',
            minWidth: 0,
            flex: '0 1 auto',
          }}
        >
          {endpoint}
        </Typography>

        <Box
          onClick={(e) => e.stopPropagation()}
          sx={{ display: 'flex', gap: 0.75, alignItems: 'center', ml: 'auto', flexShrink: 0, cursor: 'default' }}
        >
          {ping ? <CorporateTableChip label={healthLabel(ping)} intent={healthIntent(ping)} /> : null}
          {unclassified > 0 ? (
            <CorporateTableChip label={`${unclassified} sin clasificar`} intent="warning" />
          ) : null}
          <CorporateTableChip label={`${toolCount} tools`} intent="neutral" />
          {server.simulated ? <CorporateTableChip label="Sin sync" intent="warning" /> : null}
          {canEdit ? (
            <>
              <Switch
                size="small"
                checked={server.enabled}
                disabled={busy === 'toggle'}
                onChange={(_, checked) => onToggle(server, checked)}
                inputProps={{ 'aria-label': server.enabled ? 'Desactivar conector' : 'Activar conector' }}
              />
              <CorporateTableRowMenu
                items={[
                  {
                    id: 'ping',
                    label: busy === 'ping' ? 'Comprobando…' : 'Comprobar conexión',
                    icon: <NetworkCheckIcon fontSize="small" />,
                    onClick: () => onPing(server),
                    disabled: Boolean(busy),
                  },
                  {
                    id: 'discover',
                    label: busy === 'discover' ? 'Descubriendo…' : 'Descubrir tools',
                    icon: <SyncIcon fontSize="small" />,
                    onClick: () => onDiscover(server),
                    disabled: Boolean(busy),
                  },
                  {
                    id: 'edit',
                    label: 'Editar',
                    icon: <EditIcon fontSize="small" />,
                    onClick: () => onEdit(server),
                  },
                  {
                    id: 'delete',
                    label: 'Eliminar',
                    icon: <DeleteIcon fontSize="small" />,
                    destructive: true,
                    onClick: () => onDelete(server),
                  },
                ]}
              />
            </>
          ) : (
            <>
              <StatusChip status={server.enabled ? 'activo' : 'inactivo'} />
              <CorporateButton
                colorVariant="toolbar"
                size="small"
                startIcon={<NetworkCheckIcon />}
                onClick={() => onPing(server)}
                disabled={busy === 'ping'}
              >
                Comprobar
              </CorporateButton>
            </>
          )}
        </Box>
      </Box>
      {expanded ? (
        <Typography
          sx={{ fontSize: typeScale.caption, fontFamily: 'monospace', color: 'text.secondary', mt: 0.5, mb: 1, pl: 3.5 }}
        >
          Última sincronización: {server.last_sync || 'nunca'}
        </Typography>
      ) : null}
      {ping && !ping.ok && ping.error ? (
        <Alert severity="error" sx={{ mb: expanded ? 2 : 0.5, mt: expanded ? 0 : 0.5, py: 0 }}>
          {ping.error}
        </Alert>
      ) : null}
      <Collapse in={expanded} unmountOnExit>
        <Box
          sx={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 1,
            alignItems: 'center',
            mb: 1.5,
            mt: 0.5,
          }}
        >
          <ToggleButtonGroup
            size="small"
            exclusive
            value={toolFilter}
            onChange={(_, value: ToolFilter | null) => value && setToolFilter(value)}
          >
            <ToggleButton value="all">Todas ({tools.length})</ToggleButton>
            <ToggleButton value="unclassified">Sin clasificar ({unclassifiedTools.length})</ToggleButton>
          </ToggleButtonGroup>
          {canEdit && suggestionTargets.length > 0 ? (
            <CorporateButton colorVariant="toolbar" size="small" onClick={confirmSuggestions}>
              Aplicar sugerencias ({suggestionTargets.length})
            </CorporateButton>
          ) : null}
          {canEdit && selected.size > 0 ? (
            <>
              <FormControl size="small" sx={{ minWidth: 168 }}>
                <Select value={bulkGovernance} onChange={(e) => setBulkGovernance(String(e.target.value))}>
                  {GOVERNANCE_OPTIONS.filter((opt) => opt.value !== GOVERNANCE_SELECT_UNCLASSIFIED).map((opt) => (
                    <MenuItem key={opt.value} value={opt.value}>
                      {opt.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <CorporateButton colorVariant="primary" size="small" onClick={confirmUniform}>
                Clasificar {selected.size}
              </CorporateButton>
              <CorporateButton colorVariant="toolbar" size="small" onClick={() => setSelected(new Set())}>
                Quitar selección
              </CorporateButton>
            </>
          ) : null}
        </Box>
        <CorporateTable
          variant="embedded"
          density="small"
          fillHeight={false}
          pagination={
            filteredTools.length > tablePagination.rowsPerPage
              ? {
                  count: tablePagination.count,
                  page: tablePagination.page,
                  onPageChange: tablePagination.handleChangePage,
                  rowsPerPage: tablePagination.rowsPerPage,
                  onRowsPerPageChange: tablePagination.handleChangeRowsPerPage,
                }
              : undefined
          }
          columns={[
            ...(canEdit
              ? [
                  {
                    id: 'select',
                    label: '',
                    width: '48px',
                    header: (
                      <Checkbox
                        size="small"
                        checked={allFilteredSelected}
                        indeterminate={someFilteredSelected && !allFilteredSelected}
                        onChange={toggleSelectFiltered}
                        inputProps={{ 'aria-label': 'Seleccionar tools filtradas' }}
                      />
                    ),
                  },
                ]
              : []),
            { id: 'name', label: 'Tool', width: '22%' },
            { id: 'description', label: 'Descripción', width: '48%' },
            { id: 'governance', label: 'Gobierno', align: 'center' as const, width: '220px' },
          ]}
        >
          {filteredTools.length === 0 ? (
            <TableRow>
              <TableCell colSpan={colSpan} align="center" sx={{ py: 3, color: 'text.secondary' }}>
                {search.trim() || toolFilter === 'unclassified'
                  ? 'Sin tools para los filtros aplicados.'
                  : canEdit
                    ? 'Sin tools registradas. Usa «Descubrir tools» para sincronizar desde el servidor MCP.'
                    : 'Sin tools registradas.'}
              </TableCell>
            </TableRow>
          ) : (
            tablePagination.paginatedItems.map((t) => (
              <McpToolRow
                key={t.slug}
                server={server}
                tool={t}
                canEdit={canEdit}
                selected={selected.has(t.slug)}
                onToggleSelect={toggleSelect}
                onClassify={onClassify}
              />
            ))
          )}
        </CorporateTable>
        {canEdit && selected.size > 0 && filteredTools.length > tablePagination.rowsPerPage ? (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
            {selected.size} seleccionadas
            {selectedOnPage !== selected.size ? ` · ${selectedOnPage} en esta página` : ''}. El checkbox de
            cabecera marca todas las filtradas, no solo la página.
          </Typography>
        ) : null}
      </Collapse>

      <CorporateConfirmDialog
        open={Boolean(pendingBulk)}
        onClose={() => setPendingBulk(null)}
        title={pendingBulk?.kind === 'suggestions' ? 'Aplicar sugerencias' : 'Clasificar tools'}
        confirmLabel="Aplicar"
        confirmColor="primary"
        intent="discard"
        onConfirm={() => void applyPending()}
        loading={bulkSaving}
      >
        {pendingBulk?.kind === 'suggestions' ? (
          <>
            Se clasificarán <strong>{pendingBulk.items.length}</strong> tools según el nombre:{' '}
            <strong>{pendingBulk.label}</strong>. Consultas (get/list/search) irán como lectura; Excel y
            renombrado, como escritura interna; depósito u otras mutaciones, como efecto externo. Puedes
            corregir luego una a una.
          </>
        ) : (
          <>
            Vas a clasificar <strong>{pendingBulk?.label}</strong>. Las tools clasificadas se ofrecerán al
            modelo según ese gobierno.
          </>
        )}
      </CorporateConfirmDialog>
    </PageContentSection>
  );
}

export function serverMatchesSearch(server: McpServer, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (
    server.name.toLowerCase().includes(q) ||
    server.slug.toLowerCase().includes(q) ||
    (server.domain || '').toLowerCase().includes(q) ||
    (server.host || '').toLowerCase().includes(q) ||
    server.tools.some((t) => t.name.toLowerCase().includes(q) || (t.description || '').toLowerCase().includes(q))
  );
}

export { serverToolCount, serverUnclassifiedCount };
