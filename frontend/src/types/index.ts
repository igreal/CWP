export interface User {
  id: string;
  email: string;
  first_name?: string | null;
  last_name?: string | null;
  display_name: string;
  role_id?: string | null;
  role_name?: string | null;
  is_superadmin: boolean;
  is_platform_admin: boolean;
  /** Operador de la plataforma multiempresa (no el responsable de una empresa). */
  is_platform_operator?: boolean;
  permissions: string[];
  is_active: boolean;
}

export interface MyAccess {
  permisos: {
    admin: boolean;
    manage_users: boolean;
    manage_roles: boolean;
    view_dashboard: boolean;
  };
  tabs_permitidas: string[];
  permission_names: string[];
}

export interface Role {
  id: string;
  name: string;
  description?: string | null;
  is_system: boolean;
  is_active: boolean;
  permission_ids: string[];
  permission_names: string[];
}

export interface PaginatedUsers {
  items: User[];
  total: number;
  page: number;
  per_page: number;
}

export interface Permission {
  id: string;
  name: string;
  description?: string | null;
}

export type McpAccessLevel = 'none' | 'all' | 'full' | 'custom';

export interface RoleMcpToolItem {
  id: string;
  name: string;
  description?: string | null;
  allowed: boolean;
  governance?: string;
}

export interface RoleMcpGrantItem {
  mcp_server_id: string;
  mcp_server_slug: string;
  mcp_server_name: string;
  access_level: McpAccessLevel;
  tools: RoleMcpToolItem[];
}

export interface RoleMcpGrants {
  role_id: string;
  role_name: string;
  admin_bypass: boolean;
  items: RoleMcpGrantItem[];
}

export type KnowledgeGrantLevel = 'none' | 'read' | 'write';

export interface RoleKnowledgeGrantItem {
  area_slug: string;
  area_name: string;
  access_level: KnowledgeGrantLevel;
}

export interface RoleKnowledgeGrants {
  role_id: string;
  role_name: string;
  admin_bypass: boolean;
  items: RoleKnowledgeGrantItem[];
}
