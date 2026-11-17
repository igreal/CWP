import { McpAccessLevel } from '../types';

export const MCP_ACCESS_LEVELS: McpAccessLevel[] = ['none', 'all', 'full', 'custom'];

export const MCP_ACCESS_LABELS: Record<McpAccessLevel, string> = {
  none: 'Sin acceso',
  all: 'Todas las de lectura',
  full: 'Todas las tools',
  custom: 'Personalizado',
};

export const MCP_ADMIN_BYPASS_ROLES = new Set(['super_admin', 'admin']);

export function mcpAccessLabel(level: McpAccessLevel): string {
  return MCP_ACCESS_LABELS[level] || level;
}
