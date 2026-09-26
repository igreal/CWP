import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  FormControl,
  Grid,
  Menu,
  MenuItem,
  ListItemText,
  Select,
  TableCell,
  TableRow,
  Typography,
} from '@mui/material';
import MenuBookIcon from '@mui/icons-material/MenuBook';
import ShieldIcon from '@mui/icons-material/Shield';
import StorageIcon from '@mui/icons-material/Storage';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import {
  PageContentSection,
  RefreshButton,
  CorporateCard,
  CorporateTable,
  CorporateTableChip,
  SkeletonLoader,
  EmptyState,
  CorporateTableEmptyCell,
} from '../../components/ui';
import { apiService } from '../../services/api';
import {
  KnowledgeGrantLevel,
  McpAccessLevel,
  Permission,
  Role,
  RoleKnowledgeGrants,
  RoleMcpGrantItem,
  RoleMcpGrants,
} from '../../types';
import { pageContentFlexAreaSx } from '../../theme/surfaceStyles';
import {
  PERMISSION_SECTION_LABELS,
  PERMISSION_SECTION_ORDER,
  permissionLabel,
  permissionSection,
} from '../../constants/permissions';
import {
  MCP_ACCESS_LEVELS,
  MCP_ADMIN_BYPASS_ROLES,
  mcpAccessLabel,
} from '../../constants/mcpAccess';
import { roleNameIntent } from '../../utils/tableChipUtils';
import { colors, typeScale } from '../../theme/designTokens';
import { governanceLabel, isOfferedGovernance } from '../../constants/mcpGovernance';
import { governanceIntent } from '../../utils/platformStatusUtils';

import { formatRoleLabel } from '../../constants/roleLabels';

function buildGrantsPayload(items: RoleMcpGrantItem[]) {
  return items.map((item) => ({
    mcp_server_id: item.mcp_server_id,
    access_level: item.access_level,
    tool_ids:
      item.access_level === 'custom'
        ? item.tools.filter((t) => t.allowed).map((t) => t.id)
        : [],
  }));
}

const KNOWLEDGE_LEVELS: KnowledgeGrantLevel[] = ['none', 'read', 'write'];

const KNOWLEDGE_LEVEL_LABELS: Record<KnowledgeGrantLevel, string> = {
  none: 'Sin acceso',
  read: 'Lectura',
  write: 'Escritura',
};

interface ToolMenuState {
  roleId: string;
  serverId: string;
  anchorEl: HTMLElement;
}

interface RolesTabPanelProps {
  canEdit?: boolean;
}

export function RolesTabPanel({ canEdit = false }: RolesTabPanelProps) {
  const [roles, setRoles] = useState<Role[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [mcpGrantsByRole, setMcpGrantsByRole] = useState<Record<string, RoleMcpGrants>>({});
  const [knowledgeGrantsByRole, setKnowledgeGrantsByRole] = useState<
    Record<string, RoleKnowledgeGrants>
  >({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [savingRoleId, setSavingRoleId] = useState<string | null>(null);
  const [toolMenu, setToolMenu] = useState<ToolMenuState | null>(null);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const [r, p] = await Promise.all([apiService.listRoles(), apiService.listPermissions()]);
      setRoles(r);
      setPermissions(p);

      const [grantsEntries, knowledgeEntries] = await Promise.all([
        Promise.all(
          r.map(async (role) => {
            const grants = await apiService.getRoleMcpGrants(role.id);
            return [role.id, grants] as const;
          }),
        ),
        Promise.all(
          r.map(async (role) => {
            const grants = await apiService.getRoleKnowledgeGrants(role.id);
            return [role.id, grants] as const;
          }),
        ),
      ]);
      setMcpGrantsByRole(Object.fromEntries(grantsEntries));
      setKnowledgeGrantsByRole(Object.fromEntries(knowledgeEntries));
    } catch {
      setError('No se pudo cargar roles y permisos.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const persistGrants = useCallback(
    async (roleId: string, items: RoleMcpGrantItem[]) => {
      try {
        setSavingRoleId(roleId);
        const updated = await apiService.updateRoleMcpGrants(roleId, buildGrantsPayload(items));
        setMcpGrantsByRole((prev) => ({ ...prev, [roleId]: updated }));
      } catch {
        setError('No se pudo guardar el acceso MCP del rol.');
        await loadData();
      } finally {
        setSavingRoleId(null);
      }
    },
    [loadData],
  );

  const handleAccessChange = useCallback(
    (roleId: string, serverId: string, level: McpAccessLevel) => {
      const current = mcpGrantsByRole[roleId];
      if (!current || current.admin_bypass) return;

      const nextItems = current.items.map((item) =>
        item.mcp_server_id === serverId ? { ...item, access_level: level } : item,
      );
      setMcpGrantsByRole((prev) => ({ ...prev, [roleId]: { ...current, items: nextItems } }));
      persistGrants(roleId, nextItems);
    },
    [mcpGrantsByRole, persistGrants],
  );

  const handleKnowledgeChange = useCallback(
    async (roleId: string, areaSlug: string, level: KnowledgeGrantLevel) => {
      const current = knowledgeGrantsByRole[roleId];
      if (!current || current.admin_bypass) return;

      const nextItems = current.items.map((item) =>
        item.area_slug === areaSlug ? { ...item, access_level: level } : item,
      );
      setKnowledgeGrantsByRole((prev) => ({ ...prev, [roleId]: { ...current, items: nextItems } }));
      try {
        setSavingRoleId(roleId);
        const updated = await apiService.updateRoleKnowledgeGrants(
          roleId,
          nextItems.map((item) => ({ area_slug: item.area_slug, access_level: item.access_level })),
        );
        setKnowledgeGrantsByRole((prev) => ({ ...prev, [roleId]: updated }));
      } catch {
        setError('No se pudo guardar el acceso a conocimiento del rol.');
        await loadData();
      } finally {
        setSavingRoleId(null);
      }
    },
    [knowledgeGrantsByRole, loadData],
  );

  const handleToolToggle = useCallback(
    (roleId: string, serverId: string, toolId: string) => {
      const current = mcpGrantsByRole[roleId];
      if (!current || current.admin_bypass) return;

      const nextItems = current.items.map((item) => {
        if (item.mcp_server_id !== serverId) return item;
        return {
          ...item,
          tools: item.tools.map((tool) =>
            tool.id === toolId ? { ...tool, allowed: !tool.allowed } : tool,
          ),
        };
      });
      setMcpGrantsByRole((prev) => ({ ...prev, [roleId]: { ...current, items: nextItems } }));
      persistGrants(roleId, nextItems);
    },
    [mcpGrantsByRole, persistGrants],
  );

  const sortedPermissions = useMemo(() => {
    return [...permissions].sort((a, b) => {
      const sa = PERMISSION_SECTION_ORDER.indexOf(permissionSection(a.name) as typeof PERMISSION_SECTION_ORDER[number]);
      const sb = PERMISSION_SECTION_ORDER.indexOf(permissionSection(b.name) as typeof PERMISSION_SECTION_ORDER[number]);
      if (sa !== sb) return sa - sb;
      return permissionLabel(a.name, a.description).localeCompare(permissionLabel(b.name, b.description));
    });
  }, [permissions]);

  const matrixColumns = useMemo(
    () =>
      roles.map((role) => ({
        id: role.id,
        label: formatRoleLabel(role.name),
        align: 'center' as const,
        width: '140px',
      })),
    [roles],
  );

  const matrixRowsBySection = useMemo(() => {
    const sections = new Map<string, Permission[]>();
    for (const perm of sortedPermissions) {
      const section = permissionSection(perm.name);
      if (!sections.has(section)) sections.set(section, []);
      sections.get(section)!.push(perm);
    }
    return PERMISSION_SECTION_ORDER.filter((s) => sections.has(s)).map((section) => ({
      section,
      label: PERMISSION_SECTION_LABELS[section] || section,
      permissions: sections.get(section)!,
    }));
  }, [sortedPermissions]);

  const mcpServers = useMemo(() => {
    const first = roles.find((role) => mcpGrantsByRole[role.id]);
    if (!first) return [];
    return mcpGrantsByRole[first.id]?.items ?? [];
  }, [mcpGrantsByRole, roles]);

  const knowledgeAreas = useMemo(() => {
    const first = roles.find((role) => knowledgeGrantsByRole[role.id]);
    if (!first) return [];
    return knowledgeGrantsByRole[first.id]?.items ?? [];
  }, [knowledgeGrantsByRole, roles]);

  const toolMenuItem = useMemo(() => {
    if (!toolMenu) return null;
    return (
      mcpGrantsByRole[toolMenu.roleId]?.items.find(
        (item) => item.mcp_server_id === toolMenu.serverId,
      ) ?? null
    );
  }, [mcpGrantsByRole, toolMenu]);

  if (loading) {
    return <SkeletonLoader variant="table" count={8} columns={roles.length + 1 || 4} />;
  }

  return (
    <Box sx={{ ...pageContentFlexAreaSx, overflow: 'auto' }}>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 2 }}>
        <RefreshButton onClick={loadData} />
      </Box>

      <Grid container spacing={2} sx={{ mb: 2, flexShrink: 0 }}>
        {roles.map((role) => (
          <Grid item xs={12} sm={6} md={4} key={role.id}>
            <CorporateCard hover sx={{ height: '100%', p: 2 }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 1, mb: 1 }}>
                <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{formatRoleLabel(role.name)}</Typography>
                <CorporateTableChip
                  label={role.is_system ? 'Sistema' : 'Personalizado'}
                  intent={role.is_system ? 'accent' : 'neutral'}
                />
              </Box>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5, minHeight: 40 }}>
                {role.description || 'Sin descripción'}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {role.permission_names.length} permisos ·{' '}
                <Box component="span" sx={{ color: role.is_active ? colors.success.main : colors.text.disabled }}>
                  {role.is_active ? 'Activo' : 'Inactivo'}
                </Box>
              </Typography>
            </CorporateCard>
          </Grid>
        ))}
      </Grid>

      <PageContentSection
        title="Acceso MCP por rol"
        subtitle="Qué servidores y tools MCP puede usar cada rol dentro del chat de agentes."
        flex={false}
        sx={{ mb: 2 }}
      >
        {roles.length === 0 || mcpServers.length === 0 ? (
          <EmptyState
            icon={<StorageIcon sx={{ fontSize: 40 }} />}
            title="Sin servidores MCP"
            description="Registra los servidores MCP para configurar el acceso por rol."
          />
        ) : (
          <CorporateTable
            columns={[{ id: 'servidor', label: 'Servidor MCP' }, ...matrixColumns]}
            density="small"
          >
            {mcpServers.map((server) => (
              <TableRow key={server.mcp_server_id} hover>
                <TableCell>
                  <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{server.mcp_server_name}</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {server.mcp_server_slug}
                  </Typography>
                </TableCell>
                {roles.map((role) => {
                  const grants = mcpGrantsByRole[role.id];
                  const item = grants?.items.find((g) => g.mcp_server_id === server.mcp_server_id);
                  const bypass = grants?.admin_bypass || MCP_ADMIN_BYPASS_ROLES.has(role.name);

                  if (bypass) {
                    return (
                      <TableCell key={`${server.mcp_server_id}-${role.id}`} align="center">
                        <CorporateTableChip label="Bypass" intent={roleNameIntent(role.name)} />
                      </TableCell>
                    );
                  }

                  const level = item?.access_level ?? 'none';
                  const allowedCount = item?.tools.filter((t) => t.allowed).length ?? 0;
                  const totalCount = item?.tools.length ?? 0;
                  const saving = savingRoleId === role.id;

                  return (
                    <TableCell key={`${server.mcp_server_id}-${role.id}`} align="center">
                      {canEdit ? (
                        <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5 }}>
                          <FormControl size="small" sx={{ minWidth: 130 }}>
                            <Select
                              value={level}
                              onChange={(event) =>
                                handleAccessChange(
                                  role.id,
                                  server.mcp_server_id,
                                  event.target.value as McpAccessLevel,
                                )
                              }
                              disabled={saving}
                              sx={{ fontSize: typeScale.body }}
                            >
                              {MCP_ACCESS_LEVELS.map((option) => (
                                <MenuItem key={option} value={option}>
                                  {mcpAccessLabel(option)}
                                </MenuItem>
                              ))}
                            </Select>
                          </FormControl>
                          {level === 'custom' && (
                            <Button
                              size="small"
                              endIcon={<KeyboardArrowDownIcon />}
                              disabled={saving}
                              onClick={(event) =>
                                setToolMenu({
                                  roleId: role.id,
                                  serverId: server.mcp_server_id,
                                  anchorEl: event.currentTarget,
                                })
                              }
                              sx={{ fontSize: typeScale.caption, textTransform: 'none', color: colors.primary.main }}
                            >
                              {allowedCount}/{totalCount} tools
                            </Button>
                          )}
                        </Box>
                      ) : (
                        <CorporateTableChip
                          label={
                            level === 'custom'
                              ? `${allowedCount}/${totalCount} tools`
                              : mcpAccessLabel(level)
                          }
                          intent={level === 'none' ? 'neutral' : roleNameIntent(role.name)}
                        />
                      )}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
          </CorporateTable>
        )}
      </PageContentSection>

      <PageContentSection
        title="Conocimiento por rol"
        subtitle="Qué áreas de la base de conocimiento puede leer o editar cada rol (y sus usuarios en la consola)."
        flex={false}
        sx={{ mb: 2 }}
      >
        {roles.length === 0 || knowledgeAreas.length === 0 ? (
          <EmptyState
            icon={<MenuBookIcon sx={{ fontSize: 40 }} />}
            title="Sin áreas de conocimiento"
            description="Crea áreas en la página Conocimiento para configurar el acceso por rol."
          />
        ) : (
          <CorporateTable
            columns={[{ id: 'area', label: 'Área de conocimiento' }, ...matrixColumns]}
            density="small"
          >
            {knowledgeAreas.map((area) => (
              <TableRow key={area.area_slug} hover>
                <TableCell>
                  <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{area.area_name}</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {area.area_slug}
                  </Typography>
                </TableCell>
                {roles.map((role) => {
                  const grants = knowledgeGrantsByRole[role.id];
                  const item = grants?.items.find((g) => g.area_slug === area.area_slug);
                  const bypass = grants?.admin_bypass || MCP_ADMIN_BYPASS_ROLES.has(role.name);

                  if (bypass) {
                    return (
                      <TableCell key={`${area.area_slug}-${role.id}`} align="center">
                        <CorporateTableChip label="Bypass" intent={roleNameIntent(role.name)} />
                      </TableCell>
                    );
                  }

                  const level = item?.access_level ?? 'none';
                  const saving = savingRoleId === role.id;

                  return (
                    <TableCell key={`${area.area_slug}-${role.id}`} align="center">
                      {canEdit ? (
                        <FormControl size="small" sx={{ minWidth: 130 }}>
                          <Select
                            value={level}
                            onChange={(event) =>
                              handleKnowledgeChange(
                                role.id,
                                area.area_slug,
                                event.target.value as KnowledgeGrantLevel,
                              )
                            }
                            disabled={saving}
                            sx={{ fontSize: typeScale.body }}
                          >
                            {KNOWLEDGE_LEVELS.map((option) => (
                              <MenuItem key={option} value={option}>
                                {KNOWLEDGE_LEVEL_LABELS[option]}
                              </MenuItem>
                            ))}
                          </Select>
                        </FormControl>
                      ) : (
                        <CorporateTableChip
                          label={KNOWLEDGE_LEVEL_LABELS[level]}
                          intent={level === 'none' ? 'neutral' : roleNameIntent(role.name)}
                        />
                      )}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
          </CorporateTable>
        )}
      </PageContentSection>

      <Menu
        anchorEl={toolMenu?.anchorEl ?? null}
        open={Boolean(toolMenu && toolMenuItem)}
        onClose={() => setToolMenu(null)}
      >
        {toolMenu && toolMenuItem
          ? toolMenuItem.tools.map((tool) => {
              const grantable = isOfferedGovernance(tool.governance);
              return (
                <MenuItem
                  key={tool.id}
                  dense
                  disabled={savingRoleId === toolMenu.roleId || !grantable}
                  onClick={() =>
                    grantable && handleToolToggle(toolMenu.roleId, toolMenu.serverId, tool.id)
                  }
                >
                  <Checkbox checked={tool.allowed && grantable} size="small" sx={{ p: 0.5, mr: 1 }} />
                  <ListItemText
                    primary={tool.name}
                    secondary={tool.description || undefined}
                    primaryTypographyProps={{ fontSize: typeScale.body }}
                    secondaryTypographyProps={{ fontSize: typeScale.micro, sx: { maxWidth: 360 } }}
                  />
                  <CorporateTableChip
                    label={governanceLabel(tool.governance)}
                    intent={governanceIntent(tool.governance || '')}
                  />
                </MenuItem>
              );
            })
          : null}
      </Menu>

      <PageContentSection title="Matriz rol × permiso" flex={false}>
        {roles.length === 0 || permissions.length === 0 ? (
          <EmptyState
            icon={<ShieldIcon sx={{ fontSize: 40 }} />}
            title="Sin datos de permisos"
            description="No hay roles o permisos configurados todavía."
          />
        ) : (
          <CorporateTable
            columns={[{ id: 'permiso', label: 'Permiso' }, ...matrixColumns]}
            density="small"
          >
            {matrixRowsBySection.flatMap(({ section, label, permissions: sectionPerms }) => [
              <TableRow key={`section-${section}`}>
                <TableCell
                  colSpan={matrixColumns.length + 1}
                  sx={{
                    fontWeight: 700,
                    fontSize: typeScale.caption,
                    color: colors.primary.main,
                    bgcolor: colors.background.secondary,
                    py: 1,
                  }}
                >
                  {label}
                </TableCell>
              </TableRow>,
              ...sectionPerms.map((perm) => (
                <TableRow key={perm.id} hover>
                  <TableCell>{permissionLabel(perm.name, perm.description)}</TableCell>
                  {roles.map((role) => {
                    const has = role.permission_names.includes(perm.name);
                    return (
                      <TableCell key={`${perm.id}-${role.id}`} align="center">
                        <CorporateTableChip
                          label={has ? 'Sí' : '—'}
                          intent={has ? roleNameIntent(role.name) : 'neutral'}
                        />
                      </TableCell>
                    );
                  })}
                </TableRow>
              )),
            ])}
            {sortedPermissions.length === 0 ? (
              <TableRow>
                <CorporateTableEmptyCell colSpan={matrixColumns.length + 1}>
                  Sin permisos asignables
                </CorporateTableEmptyCell>
              </TableRow>
            ) : null}
          </CorporateTable>
        )}
      </PageContentSection>
    </Box>
  );
}
