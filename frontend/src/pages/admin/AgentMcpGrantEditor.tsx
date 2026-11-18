import { useState } from 'react';
import {
  Box,
  Button,
  Checkbox,
  Chip,
  CircularProgress,
  FormControl,
  ListItemText,
  Menu,
  MenuItem,
  Select,
  Typography,
} from '@mui/material';
import HubIcon from '@mui/icons-material/Hub';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';

import { McpAccessLevel } from '../../types';
import { colors } from '../../constants/nav';
import { CorporateTableChip } from '../../components/ui';
import { governanceLabel, isOfferedGovernance, requiresExplicitGrant } from '../../constants/mcpGovernance';
import { governanceIntent } from '../../utils/platformStatusUtils';
import {
  MCP_ACCESS_LABELS,
  MCP_ACCESS_LEVELS,
  McpGrantDraft,
  allowedToolsSummary,
  setGrantLevel,
  toggleGrantTool,
} from './agentMcpGrants';

import { typeScale } from '../../theme/designTokens';

type Props = {
  grants: McpGrantDraft[];
  onChange?: (grants: McpGrantDraft[]) => void;
  savingSlug?: string | null;
  readOnly?: boolean;
};

export function AgentMcpGrantEditor({ grants, onChange, savingSlug, readOnly = false }: Props) {
  const [toolMenu, setToolMenu] = useState<{ slug: string; anchor: HTMLElement } | null>(null);
  const menuGrant = toolMenu ? grants.find((g) => g.mcp_slug === toolMenu.slug) : null;

  const handleLevelChange = (slug: string, level: McpAccessLevel) => {
    onChange?.(setGrantLevel(grants, slug, level));
  };

  const handleToolToggle = (slug: string, toolId: string) => {
    onChange?.(toggleGrantTool(grants, slug, toolId));
  };

  return (
    <>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
        {grants.map((g) => (
          <Box
            key={g.mcp_slug}
            sx={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 1,
              p: 1.5,
              border: `1px solid ${colors.border.subtle}`,
              borderRadius: 1,
              bgcolor: g.access_level !== 'none' ? colors.background.crema : colors.background.default,
              flexWrap: 'wrap',
            }}
          >
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, minWidth: 0, flex: 1 }}>
              <HubIcon
                sx={{ fontSize: 18, color: g.access_level !== 'none' ? colors.primary.main : colors.icon.disabled }}
              />
              <Box sx={{ minWidth: 0 }}>
                <Typography sx={{ fontWeight: 600, fontSize: typeScale.body }}>{g.mcp_name}</Typography>
                <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary }}>
                  {g.mcp_slug}
                  {!g.server_enabled && ' · pausado en plataforma'}
                </Typography>
              </Box>
            </Box>

            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexShrink: 0 }}>
              {readOnly ? (
                <Chip
                  size="small"
                  label={MCP_ACCESS_LABELS[g.access_level] ?? g.access_level}
                  color={g.access_level !== 'none' ? 'success' : 'default'}
                  variant={g.access_level !== 'none' ? 'filled' : 'outlined'}
                />
              ) : savingSlug === g.mcp_slug || savingSlug === 'all' ? (
                <CircularProgress size={22} />
              ) : (
                <FormControl size="small" sx={{ minWidth: 150 }}>
                  <Select
                    value={g.access_level}
                    onChange={(e) => handleLevelChange(g.mcp_slug, e.target.value as McpAccessLevel)}
                  >
                    {MCP_ACCESS_LEVELS.map((level) => (
                      <MenuItem key={level} value={level}>
                        {MCP_ACCESS_LABELS[level]}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              )}

              {g.access_level === 'all' && g.tools.some((t) => requiresExplicitGrant(t.governance)) && (
                <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary', maxWidth: 240 }}>
                  Escritura interna y efecto externo se conceden tool a tool.
                </Typography>
              )}
              {g.access_level === 'custom' && g.tools.length > 0 && (
                readOnly ? (
                  <Typography sx={{ fontSize: typeScale.caption, color: 'text.secondary' }}>
                    {allowedToolsSummary(g)}
                  </Typography>
                ) : (
                  <Button
                    size="small"
                    variant="outlined"
                    endIcon={<KeyboardArrowDownIcon />}
                    disabled={Boolean(savingSlug)}
                    onClick={(e) => setToolMenu({ slug: g.mcp_slug, anchor: e.currentTarget })}
                  >
                    {allowedToolsSummary(g)}
                  </Button>
                )
              )}
            </Box>
          </Box>
        ))}
      </Box>

      <Menu
        anchorEl={toolMenu?.anchor ?? null}
        open={Boolean(toolMenu && menuGrant)}
        onClose={() => setToolMenu(null)}
      >
        {menuGrant?.tools.map((tool) => {
          const grantable = isOfferedGovernance(tool.governance);
          return (
            <MenuItem
              key={tool.id}
              dense
              disabled={Boolean(savingSlug) || !grantable}
              onClick={() => grantable && handleToolToggle(menuGrant.mcp_slug, tool.id)}
            >
              <Checkbox checked={tool.allowed && grantable} size="small" sx={{ p: 0.5, mr: 1 }} />
              <ListItemText
                primary={tool.name}
                secondary={tool.description || undefined}
                primaryTypographyProps={{ fontFamily: 'monospace', fontSize: typeScale.caption }}
              />
              <CorporateTableChip
                label={governanceLabel(tool.governance)}
                intent={governanceIntent(tool.governance || '')}
              />
            </MenuItem>
          );
        })}
      </Menu>
    </>
  );
}
