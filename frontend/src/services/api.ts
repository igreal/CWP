import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import {
  User,
  MyAccess,
  PaginatedUsers,
  Role,
  Permission,
  RoleMcpGrants,
  McpAccessLevel,
  RoleKnowledgeGrants,
  KnowledgeGrantLevel,
} from '../types';
import {
  Agent,
  AgentBrief,
  AgentBundlePatchResult,
  AgentUpdatePayload,
  DashboardSummary,
  LlmPriceVersion,
  LlmPriceVersionPayload,
  KnowledgeArea,
  KnowledgeAreaPayload,
  KnowledgeFile,
  KnowledgeTree,
  McpServer,
  McpRuntime,
  McpPingResult,
  McpServerPayload,
  Skill,
  SkillArea,
  SkillAreaPayload,
  SkillBrief,
  SkillImportPayload,
  SkillImportResult,
  SkillPayload,
  SkillTree,
} from '../types/platform';
import {
  ChatUsage,
  AuditEvent,
  ChatSession,
  ChatStreamEvent,
  ConsultableAgent,
  InboxSummary,
  SendMessageResult,
} from '../types/inbox';
import { AgentRun, RunDetail, RunFile, RunStreamEvent } from '../types/runs';
import type {
  OrgChart,
  OrgMeta,
  OrgOverview,
  PersonPayload,
  PositionPayload,
  ProcessDetail,
  ProcessPayload,
  ProcessSummary,
  UnitPayload,
} from '../types/org';
import type { ProcessLive } from '../types/processLive';
import {
  addCsrfToHeaders,
  getCsrfToken,
  hydrateCsrfFromCookie,
  readCsrfFromCookie,
  setCsrfToken,
} from '../utils/csrf';
import { normalizeDashboardSummary } from '../utils/dashboardSummary';
import { dropJsonContentTypeForFormData } from '../utils/formDataRequest';

import type { CollabTicket, DepartmentApp, OfficeConfig, ToolCallOutcome, UiResource, WorkspaceAction, WorkspaceApp, WorkspaceArtifact } from '../types/workspace';
import type { SalaFeedItem, SalaPresetMember, SalaRoom } from '../types/sala';

interface SalaPreset {
  miembros: SalaPresetMember[];
  moderador: string;
}

const API_URL = import.meta.env.VITE_API_URL || '/api';
/** Tope absoluto de una consulta con streaming activo (5 min). */
const CHAT_STREAM_MAX_DURATION_MS = 300_000;
/** Sin eventos SSE (incl. keepalive) durante este tiempo → consulta colgada. */
const CHAT_STREAM_IDLE_TIMEOUT_MS = 90_000;
/** Fallback POST sin streaming. */
const CHAT_MESSAGE_TIMEOUT_MS = CHAT_STREAM_MAX_DURATION_MS;

type StreamTimeoutController = {
  signal: AbortSignal;
  touch: () => void;
  dispose: () => void;
};

function createStreamTimeoutController(): StreamTimeoutController {
  const controller = new AbortController();
  let idleTimer: ReturnType<typeof setTimeout> | null = null;
  let maxTimer: ReturnType<typeof setTimeout> | null = null;

  const dispose = () => {
    if (idleTimer) clearTimeout(idleTimer);
    if (maxTimer) clearTimeout(maxTimer);
    idleTimer = null;
    maxTimer = null;
  };

  const touch = () => {
    if (idleTimer) clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      dispose();
      controller.abort(new DOMException('CHAT_IDLE_TIMEOUT', 'AbortError'));
    }, CHAT_STREAM_IDLE_TIMEOUT_MS);
  };

  maxTimer = setTimeout(() => {
    dispose();
    controller.abort(new DOMException('CHAT_MAX_DURATION', 'AbortError'));
  }, CHAT_STREAM_MAX_DURATION_MS);

  touch();

  return { signal: controller.signal, touch, dispose };
}

const OAUTH_ACCESS_KEY = 'cwp_oauth_access';
const OAUTH_REFRESH_KEY = 'cwp_oauth_refresh';

let memoryAccessToken: string | null = null;
let memoryRefreshToken: string | null = null;
let refreshInFlight: Promise<void> | null = null;

export function setOAuthTokens(accessToken: string, refreshToken?: string): void {
  memoryAccessToken = accessToken;
  if (refreshToken) {
    memoryRefreshToken = refreshToken;
  }
  try {
    sessionStorage.setItem(OAUTH_ACCESS_KEY, accessToken);
    if (refreshToken) {
      sessionStorage.setItem(OAUTH_REFRESH_KEY, refreshToken);
    }
  } catch {
    // sessionStorage no disponible (modo privado estricto): el token vive en memoria.
  }
}

export function getAccessToken(): string | null {
  if (memoryAccessToken) return memoryAccessToken;
  try {
    return sessionStorage.getItem(OAUTH_ACCESS_KEY);
  } catch {
    return null;
  }
}

export function getRefreshToken(): string | null {
  if (memoryRefreshToken) return memoryRefreshToken;
  try {
    return sessionStorage.getItem(OAUTH_REFRESH_KEY);
  } catch {
    return null;
  }
}

export function clearOAuthTokens(): void {
  memoryAccessToken = null;
  memoryRefreshToken = null;
  try {
    sessionStorage.removeItem(OAUTH_ACCESS_KEY);
    sessionStorage.removeItem(OAUTH_REFRESH_KEY);
  } catch {
    // ignore
  }
}

export function consumeOAuthHashTokens(): boolean {
  if (typeof window === 'undefined') return false;
  const rawHash = (window.location.hash || '').replace(/^#/, '');
  const hashParams = rawHash ? new URLSearchParams(rawHash) : null;
  const searchParams = new URLSearchParams(window.location.search);
  const access = hashParams?.get('oauth_token') ?? searchParams.get('oauth_token');
  const refresh = hashParams?.get('oauth_refresh') ?? searchParams.get('oauth_refresh');
  if (!access) return false;
  setOAuthTokens(access, refresh || undefined);
  const url = new URL(window.location.href);
  url.hash = '';
  url.searchParams.delete('oauth_token');
  url.searchParams.delete('oauth_refresh');
  window.history.replaceState(null, '', `${url.pathname}${url.search}`);
  return true;
}

type HeaderBag = {
  [key: string]: unknown;
  get?(name: string): unknown;
};

/** Persiste CSRF y tokens de sesión desde headers de login/refresh. */
export function persistSessionFromHeaders(headers: HeaderBag | undefined | null): void {
  if (!headers) return;
  const read = (name: string): string => {
    const fromGet = headers.get?.(name);
    const raw = fromGet ?? headers[name] ?? headers[name.toLowerCase()];
    if (raw == null) return '';
    return String(Array.isArray(raw) ? raw[0] : raw).trim();
  };
  const csrf = read('x-csrf-token');
  if (csrf) setCsrfToken(csrf);
  const access = read('x-access-token');
  const refresh = read('x-refresh-token');
  if (access) setOAuthTokens(access, refresh || undefined);
}

function isCsrfForbidden(status: number | undefined, detail: unknown): boolean {
  if (status !== 403) return false;
  const text = typeof detail === 'string' ? detail : '';
  return text.toLowerCase().includes('csrf');
}

async function refreshAccessToken(): Promise<void> {
  if (!refreshInFlight) {
    const storedRefresh = getRefreshToken();
    refreshInFlight = axios
      .post(
        `${API_URL}/auth/refresh`,
        storedRefresh ? { refresh_token: storedRefresh } : {},
        { withCredentials: true, timeout: 15000 },
      )
      .then((response) => {
        persistSessionFromHeaders(response.headers);
        hydrateCsrfFromCookie();
      })
      .finally(() => {
        refreshInFlight = null;
      });
  }
  await refreshInFlight;
}

class ApiService {
  private api: AxiosInstance;

  constructor() {
    this.api = axios.create({
      baseURL: API_URL,
      withCredentials: true,
      timeout: 30000,
      headers: { 'Content-Type': 'application/json' },
    });

    this.api.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
      // Sin esto axios 1.x convierte el FormData a JSON (Content-Type por
      // defecto application/json) y FastAPI Form() no ve text/files.
      dropJsonContentTypeForFormData(config.headers, config.data);

      // Tras recargar la página el token CSRF sólo vive en memoria, y ahí se pierde.
      // La cookie `csrf_token` se emite con httponly=false, pero pertenece al dominio
      // del backend (be-cwp…), así que `document.cookie` NUNCA la ve desde el front
      // (cwp…): el double-submit no puede funcionar entre subdominios distintos.
      // Sin esto, la primera petición mutante después de cada recarga sale sin token,
      // el backend responde 403 y — si es multipart — el FormData ya no se puede
      // reenviar, así que el usuario tiene que repetir la subida a mano.
      // Pedimos el token ANTES de enviar en vez de reaccionar al 403.
      const method = (config.method || 'get').toUpperCase();
      const mutates = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method);
      const isAuthCall = String(config.url || '').includes('/auth/');
      if (mutates && !isAuthCall && !getCsrfToken() && !readCsrfFromCookie()) {
        try {
          await refreshAccessToken();
        } catch {
          // Sin sesión válida seguimos: el 401 de la respuesta hará su trabajo.
        }
      }
      addCsrfToHeaders(config.headers as Record<string, string>, config.method);
      const bearer = getAccessToken();
      if (bearer && config.headers && !config.headers.Authorization) {
        config.headers.Authorization = `Bearer ${bearer}`;
      }
      return config;
    });

    this.api.interceptors.response.use(
      (response) => {
        persistSessionFromHeaders(response.headers);
        return response;
      },
      async (error: AxiosError) => {
        const config = error.config as (InternalAxiosRequestConfig & {
          _retriedAfterRefresh?: boolean;
          _retriedAfterCsrf?: boolean;
        }) | undefined;
        const status = error.response?.status;
        const url = config?.url ?? '';
        const detail = (error.response?.data as { detail?: string } | undefined)?.detail;

        // Un FormData con File se consume al enviarlo: reintentar el mismo
        // config llega sin body (422). Se refresca el token para que el
        // siguiente intento del usuario funcione, pero no se reenvía.
        const isMultipart = typeof FormData !== 'undefined' && config?.data instanceof FormData;

        if (
          status === 403 &&
          config &&
          !config._retriedAfterCsrf &&
          isCsrfForbidden(status, detail)
        ) {
          config._retriedAfterCsrf = true;
          try {
            await refreshAccessToken();
            if (!isMultipart) return this.api(config);
          } catch {
            setCsrfToken(null);
          }
        }

        if (
          status === 401 &&
          config &&
          !config._retriedAfterRefresh &&
          !url.includes('/auth/login') &&
          !url.includes('/auth/refresh') &&
          !url.includes('/auth/oauth')
        ) {
          config._retriedAfterRefresh = true;
          try {
            await refreshAccessToken();
            if (!isMultipart) return this.api(config);
          } catch {
            setCsrfToken(null);
          }
        }
        return Promise.reject(error);
      },
    );
  }

  /** Cliente HTTP con sesión, CSRF y reintentos (módulos de plataforma multiempresa). */
  get http(): AxiosInstance {
    return this.api;
  }

  async requestPasswordReset(email: string): Promise<void> {
    await this.api.post('/auth/recuperar-password', { email });
  }

  async requestMagicLink(email: string): Promise<{ message: string; dev_link?: string }> {
    const { data } = await this.api.post('/auth/magic-link', { email });
    return data;
  }

  async resendMagicLink(userId: string): Promise<{ status: string; sent: boolean; dev_link?: string }> {
    const { data } = await this.api.post(`/admin/users/${userId}/magic-link`);
    return data;
  }

  async needsFirstAdmin(): Promise<boolean> {
    const { data } = await this.api.get('/auth/needs-first-admin');
    return Boolean(data?.needs);
  }

  async createFirstAdmin(payload: {
    email: string;
    password: string;
    first_name: string;
    last_name: string;
  }): Promise<void> {
    const { data } = await this.api.get('/auth/setup-token');
    const setupToken = data?.setup_token;
    if (!setupToken) {
      throw new Error('No se ha podido obtener el token de inicialización');
    }
    await this.api.post('/auth/create-first-admin', payload, {
      headers: { 'X-Setup-Token': setupToken },
    });
  }

  async getMicrosoftOAuthStatus(): Promise<boolean> {
    const { data } = await this.api.get('/auth/oauth/microsoft/status');
    return Boolean(data?.enabled);
  }

  async getMicrosoftOAuthUrl(): Promise<{ authorization_url: string }> {
    const { data } = await this.api.get('/auth/oauth/microsoft/url');
    return data;
  }

  async login(email: string, password: string): Promise<User> {
    hydrateCsrfFromCookie();
    const { data, headers } = await this.api.post('/auth/login', { email, password });
    persistSessionFromHeaders(headers);
    hydrateCsrfFromCookie();
    if (data.user) return data.user;
    return this.getCurrentUser();
  }

  async logout(): Promise<void> {
    try {
      await this.api.post('/auth/logout', {});
    } finally {
      clearOAuthTokens();
      setCsrfToken(null);
    }
  }

  async getCurrentUser(): Promise<User> {
    const { data } = await this.api.get('/auth/me');
    return data;
  }

  async bootstrapSession(): Promise<User> {
    hydrateCsrfFromCookie();
    try {
      return await this.getCurrentUser();
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.status === 401) {
        await refreshAccessToken();
        return this.getCurrentUser();
      }
      throw err;
    }
  }

  async getMyAccess(): Promise<MyAccess> {
    const { data } = await this.api.get('/access/me');
    return data;
  }

  async listUsers(params?: {
    page?: number;
    per_page?: number;
    q?: string;
    role_id?: string;
    is_active?: boolean;
  }): Promise<PaginatedUsers> {
    const { data } = await this.api.get('/admin/users', { params: params ?? { page: 1 } });
    return data;
  }

  async getUser(userId: string): Promise<User> {
    const { data } = await this.api.get(`/admin/users/${userId}`);
    return data;
  }

  async createUser(payload: {
    email: string;
    password?: string;
    role_id: string;
    first_name?: string;
    last_name?: string;
    locale?: string;
  }): Promise<User> {
    const { data } = await this.api.post('/admin/users', payload);
    return data;
  }

  async updateUser(
    userId: string,
    payload: {
      email?: string;
      first_name?: string;
      last_name?: string;
      role_id?: string;
      is_active?: boolean;
      locale?: string;
    },
  ): Promise<User> {
    const { data } = await this.api.patch(`/admin/users/${userId}`, payload);
    return data;
  }

  async deactivateUser(userId: string, reason?: string): Promise<User> {
    const { data } = await this.api.post(`/admin/users/${userId}/deactivate`, { reason: reason ?? null });
    return data;
  }

  async resetUserPassword(userId: string, newPassword: string): Promise<void> {
    await this.api.post(`/admin/users/${userId}/reset-password`, { new_password: newPassword });
  }

  async listRoles(): Promise<Role[]> {
    const { data } = await this.api.get('/admin/roles');
    return data;
  }

  async createRole(payload: {
    name: string;
    description?: string;
    permission_ids?: string[];
  }): Promise<Role> {
    const { data } = await this.api.post('/admin/roles', payload);
    return data;
  }

  async updateRole(
    roleId: string,
    payload: {
      name?: string;
      description?: string;
      is_active?: boolean;
      permission_ids?: string[];
    },
  ): Promise<Role> {
    const { data } = await this.api.patch(`/admin/roles/${roleId}`, payload);
    return data;
  }

  async deleteRole(roleId: string): Promise<void> {
    await this.api.delete(`/admin/roles/${roleId}`);
  }

  async listPermissions(): Promise<Permission[]> {
    const { data } = await this.api.get('/admin/permissions');
    return data;
  }

  async getRoleMcpGrants(roleId: string): Promise<RoleMcpGrants> {
    const { data } = await this.api.get(`/admin/roles/${roleId}/mcp-grants`);
    return data;
  }

  async updateRoleMcpGrants(
    roleId: string,
    grants: Array<{ mcp_server_id: string; access_level: McpAccessLevel; tool_ids: string[] }>,
  ): Promise<RoleMcpGrants> {
    const { data } = await this.api.put(`/admin/roles/${roleId}/mcp-grants`, { grants });
    return data;
  }

  async getDashboardSummary(params?: {
    days?: number;
    include_dry_run?: boolean;
    period?: 'rolling' | 'month';
  }): Promise<DashboardSummary> {
    const { data } = await this.api.get('/platform/dashboard/summary', { params });
    const summary = normalizeDashboardSummary(data);
    if (!summary) {
      throw new Error('Respuesta de dashboard inválida');
    }
    return summary;
  }

  async listLlmPrices(): Promise<LlmPriceVersion[]> {
    const { data } = await this.api.get('/platform/llm-prices');
    return data;
  }

  async createLlmPrice(payload: LlmPriceVersionPayload): Promise<LlmPriceVersion> {
    const { data } = await this.api.post('/platform/llm-prices', payload);
    return data;
  }

  async listAgents(opts?: { includeArchived?: boolean }): Promise<AgentBrief[]> {
    const { data } = await this.api.get('/platform/agents', {
      params: opts?.includeArchived ? { include_archived: true } : undefined,
    });
    return data;
  }

  async getAgent(slug: string): Promise<Agent> {
    const { data } = await this.api.get(`/platform/agents/${slug}`);
    return data;
  }

  async updateAgent(slug: string, payload: AgentUpdatePayload): Promise<Agent> {
    const { data } = await this.api.patch(`/platform/agents/${slug}`, payload);
    return data;
  }

  async createAgent(payload: import('../types/platform').AgentCreatePayload): Promise<Agent> {
    const { data } = await this.api.post('/platform/agents', payload);
    return data;
  }

  async duplicateAgent(slug: string): Promise<Agent> {
    const { data } = await this.api.post(`/platform/agents/${slug}/duplicate`);
    return data;
  }

  async archiveAgent(slug: string): Promise<Agent> {
    const { data } = await this.api.post(`/platform/agents/${slug}/archive`);
    return data;
  }

  async restoreAgent(slug: string): Promise<Agent> {
    const { data } = await this.api.post(`/platform/agents/${slug}/restore`);
    return data;
  }

  async deleteAgent(slug: string): Promise<void> {
    await this.api.delete(`/platform/agents/${slug}`);
  }

  async previewAgentBundlePatch(slug: string, text: string): Promise<AgentBundlePatchResult> {
    const { data } = await this.api.post(`/platform/agents/${slug}/bundle-patch`, {
      text,
      dry_run: true,
    });
    return data;
  }

  async applyAgentBundlePatch(slug: string, text: string): Promise<AgentBundlePatchResult> {
    const { data } = await this.api.post(`/platform/agents/${slug}/bundle-patch`, {
      text,
      dry_run: false,
    });
    return data;
  }

  async downloadAgentBundle(slug: string): Promise<void> {
    const { data } = await this.api.get(`/platform/agents/${slug}/export`, {
      responseType: 'blob',
      timeout: 60000,
    });
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `agente-${slug}-configuracion.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async getAgentAccess(slug: string): Promise<import('../types/platform').AgentAccessGrant[]> {
    const { data } = await this.api.get(`/platform/agents/${slug}/access`);
    return data;
  }

  async putAgentAccess(
    slug: string,
    grants: Array<{ principal_type: string; principal_id: string; level: string }>,
  ): Promise<import('../types/platform').AgentAccessGrant[]> {
    const { data } = await this.api.put(`/platform/agents/${slug}/access`, grants);
    return data;
  }

  async listRolesPicker(): Promise<Array<{ id: string; name: string }>> {
    const { data } = await this.api.get('/platform/roles/picker');
    return data;
  }

  async searchUsersPicker(q?: string): Promise<
    Array<{ id: string; email: string; display_name: string }>
  > {
    const { data } = await this.api.get('/platform/users/picker', { params: { q: q || undefined } });
    return data;
  }

  async getUserPickerEntry(userId: string): Promise<{ id: string; email: string; display_name: string }> {
    const { data } = await this.api.get(`/platform/users/picker/${userId}`);
    return data;
  }

  async getPlatformRuntime(): Promise<import('../types/platform').PlatformRuntime> {
    const { data } = await this.api.get('/platform/runtime');
    return data;
  }

  async updatePlatformRuntime(
    payload: Partial<import('../types/platform').PlatformRuntime>,
  ): Promise<import('../types/platform').PlatformRuntime> {
    const { data } = await this.api.patch('/platform/runtime', payload);
    return data;
  }

  async getLlmStatus(): Promise<Record<string, unknown>> {
    const { data } = await this.api.get('/platform/llm/status');
    return data;
  }

  async pingLlm(): Promise<import('../types/platform').LlmPingResult> {
    const { data } = await this.api.post('/platform/llm/ping');
    return data;
  }

  async listMcpServers(): Promise<McpServer[]> {
    const { data } = await this.api.get('/platform/mcp-servers');
    return data;
  }

  async getMcpRuntime(): Promise<McpRuntime> {
    const { data } = await this.api.get('/platform/mcp-servers/runtime');
    return data;
  }

  async createMcpServer(payload: McpServerPayload): Promise<McpServer> {
    const { data } = await this.api.post('/platform/mcp-servers', payload);
    return data;
  }

  async updateMcpServer(slug: string, payload: Partial<McpServerPayload>): Promise<McpServer> {
    const { data } = await this.api.patch(`/platform/mcp-servers/${slug}`, payload);
    return data;
  }

  async deleteMcpServer(slug: string): Promise<void> {
    await this.api.delete(`/platform/mcp-servers/${slug}`);
  }

  async toggleMcpServer(slug: string, enabled: boolean): Promise<McpServer> {
    const { data } = await this.api.post(`/platform/mcp-servers/${slug}/toggle`, { enabled });
    return data;
  }

  async pingMcpServer(slug: string): Promise<McpPingResult> {
    const { data } = await this.api.post(`/platform/mcp-servers/${slug}/ping`);
    return data;
  }

  async discoverMcpServerTools(slug: string): Promise<McpServer> {
    const { data } = await this.api.post(`/platform/mcp-servers/${slug}/discover`);
    return data;
  }

  async updateMcpToolGovernance(
    serverSlug: string,
    toolSlug: string,
    governance: string,
  ): Promise<{ id: string; slug: string; name: string; governance: string }> {
    const { data } = await this.api.patch(`/platform/mcp-servers/${serverSlug}/tools/${toolSlug}`, {
      governance,
    });
    return data;
  }

  async updateMcpToolsGovernance(
    serverSlug: string,
    items: Array<{ slug: string; governance: string }>,
  ): Promise<{ tools: Array<{ id: string; slug: string; name: string; governance: string }>; updated: number }> {
    const { data } = await this.api.patch(`/platform/mcp-servers/${serverSlug}/tools`, { items });
    return data;
  }

  async listSkills(areaPath?: string): Promise<SkillBrief[]> {
    const { data } = await this.api.get('/platform/skills', {
      params: areaPath ? { area_path: areaPath } : undefined,
    });
    return data;
  }

  async listSkillAreas(): Promise<SkillArea[]> {
    const { data } = await this.api.get('/platform/skill-areas');
    return data;
  }

  async createSkillArea(payload: SkillAreaPayload): Promise<SkillArea> {
    const { data } = await this.api.post('/platform/skill-areas', payload);
    return data;
  }

  async updateSkillArea(id: string, payload: Partial<SkillAreaPayload>): Promise<SkillArea> {
    const { data } = await this.api.patch(`/platform/skill-areas/${id}`, payload);
    return data;
  }

  async deleteSkillArea(id: string): Promise<void> {
    await this.api.delete(`/platform/skill-areas/${id}`);
  }

  async getSkillTree(path: string): Promise<SkillTree> {
    const { data } = await this.api.get('/platform/skill-areas/tree', { params: { path } });
    return data;
  }

  async getSkill(slug: string): Promise<Skill> {
    const { data } = await this.api.get(`/platform/skills/${slug}`);
    return data;
  }

  async createSkill(payload: SkillPayload): Promise<Skill> {
    const { data } = await this.api.post('/platform/skills', payload);
    return data;
  }

  async importSkills(payload: SkillImportPayload): Promise<SkillImportResult[]> {
    const { data } = await this.api.post('/platform/skills/import', payload);
    return data.results ?? [];
  }

  async updateSkill(slug: string, payload: Partial<SkillPayload>): Promise<Skill> {
    const { data } = await this.api.patch(`/platform/skills/${slug}`, payload);
    return data;
  }

  async publishSkill(slug: string): Promise<Skill> {
    const { data } = await this.api.post(`/platform/skills/${slug}/publish`);
    return data;
  }

  async archiveSkill(slug: string): Promise<Skill> {
    const { data } = await this.api.post(`/platform/skills/${slug}/archive`);
    return data;
  }

  async rollbackSkill(slug: string, versionIndex: number): Promise<Skill> {
    const { data } = await this.api.post(`/platform/skills/${slug}/rollback`, {
      version_index: versionIndex,
    });
    return data;
  }

  async deleteSkill(slug: string): Promise<void> {
    await this.api.delete(`/platform/skills/${slug}`);
  }

  // --- Base de conocimiento: áreas + grafo de ficheros en Blob ---

  async listKnowledgeAreas(): Promise<KnowledgeArea[]> {
    const { data } = await this.api.get('/platform/knowledge/areas');
    return data;
  }

  async createKnowledgeArea(payload: KnowledgeAreaPayload): Promise<KnowledgeArea> {
    const { data } = await this.api.post('/platform/knowledge/areas', payload);
    return data;
  }

  async updateKnowledgeArea(
    slug: string,
    payload: Partial<KnowledgeAreaPayload>,
  ): Promise<KnowledgeArea> {
    const { data } = await this.api.patch(`/platform/knowledge/areas/${slug}`, payload);
    return data;
  }

  async deleteKnowledgeArea(slug: string): Promise<void> {
    await this.api.delete(`/platform/knowledge/areas/${slug}`);
  }

  async getKnowledgeTree(path = ''): Promise<KnowledgeTree> {
    const { data } = await this.api.get('/platform/knowledge/tree', { params: { path } });
    return data;
  }

  async readKnowledgeFile(path: string): Promise<KnowledgeFile> {
    const { data } = await this.api.get('/platform/knowledge/file', { params: { path } });
    return data;
  }

  async writeKnowledgeFile(path: string, content: string): Promise<KnowledgeFile> {
    const { data } = await this.api.put('/platform/knowledge/file', { path, content });
    return data;
  }

  async uploadKnowledgeFile(folder: string, file: File): Promise<KnowledgeFile> {
    const form = new FormData();
    form.append('folder', folder);
    form.append('file', file);
    const { data } = await this.api.post('/platform/knowledge/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  }

  async deleteKnowledgeFile(path: string): Promise<void> {
    await this.api.delete('/platform/knowledge/file', { params: { path } });
  }

  async downloadKnowledgeFile(path: string): Promise<Blob> {
    const { data } = await this.api.get('/platform/knowledge/file/download', {
      params: { path },
      responseType: 'blob',
    });
    return data;
  }

  async getRoleKnowledgeGrants(roleId: string): Promise<RoleKnowledgeGrants> {
    const { data } = await this.api.get(`/admin/roles/${roleId}/knowledge-grants`);
    return data;
  }

  async updateRoleKnowledgeGrants(
    roleId: string,
    grants: Array<{ area_slug: string; access_level: KnowledgeGrantLevel }>,
  ): Promise<RoleKnowledgeGrants> {
    const { data } = await this.api.put(`/admin/roles/${roleId}/knowledge-grants`, { grants });
    return data;
  }

  async getInboxSummary(): Promise<InboxSummary> {
    const { data } = await this.api.get('/inbox/summary');
    return data;
  }

  // --- Motor de ejecución de ciclos (agent_runs) ---

  async launchRun(
    agentSlug: string,
    opts?: {
      message?: string;
      initialInputs?: Record<string, unknown>;
      dryRun?: boolean;
      files?: { key: string; file: File }[];
    },
  ): Promise<RunDetail> {
    // Multipart: permite adjuntar ficheros cuya referencia entra al contexto del ciclo.
    const form = new FormData();
    if (opts?.message) form.append('message', opts.message);
    if (opts?.initialInputs) form.append('initial_inputs', JSON.stringify(opts.initialInputs));
    form.append('dry_run', String(opts?.dryRun ?? false));
    const files = opts?.files ?? [];
    if (files.length > 0) {
      form.append('file_keys', JSON.stringify(files.map((f) => f.key)));
      files.forEach((f) => form.append('files', f.file, f.file.name));
    }
    const { data } = await this.api.post(`/agents/${agentSlug}/runs`, form, {
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data;
  }

  async uploadRunFile(runId: string, file: File, contextKey?: string): Promise<RunFile> {
    const form = new FormData();
    form.append('file', file, file.name);
    if (contextKey) form.append('context_key', contextKey);
    const { data } = await this.api.post(`/runs/${runId}/files`, form, {
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data;
  }

  async fetchRunFileBlob(runId: string, fileId: string): Promise<Blob> {
    const { data } = await this.api.get(`/runs/${runId}/files/${fileId}/download`, {
      responseType: 'blob',
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data as Blob;
  }

  async downloadRunFile(runId: string, fileId: string, filename: string): Promise<void> {
    const data = await this.fetchRunFileBlob(runId, fileId);
    const url = URL.createObjectURL(data);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async downloadRunTrace(runId: string, filename: string): Promise<void> {
    const { data } = await this.api.get(`/runs/${runId}/trace/download`, {
      responseType: 'blob',
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async listAgentRuns(agentSlug: string): Promise<AgentRun[]> {
    const { data } = await this.api.get(`/agents/${agentSlug}/runs`);
    return data;
  }

  async getRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.get(`/runs/${runId}`);
    return data;
  }

  async provideRunInputs(runId: string, values: Record<string, unknown>): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/inputs`, { values }, {
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data;
  }

  async provideRunInputsStream(
    runId: string,
    values: Record<string, unknown>,
    onEvent: (event: RunStreamEvent) => void,
  ): Promise<RunDetail> {
    return this.postRunStream(`/runs/${runId}/inputs/stream`, JSON.stringify({ values }), onEvent);
  }

  async resolveRunApproval(
    runId: string,
    approvalId: string,
    verdict: 'ok' | 'no_ok',
    payload?: unknown,
    comment?: string,
  ): Promise<RunDetail> {
    const { data } = await this.api.post(
      `/runs/${runId}/approvals/${approvalId}`,
      { verdict, payload: payload ?? null, comment: comment ?? null },
      { timeout: CHAT_MESSAGE_TIMEOUT_MS },
    );
    return data;
  }

  async resolveRunApprovalStream(
    runId: string,
    approvalId: string,
    verdict: 'ok' | 'no_ok',
    payload: unknown | undefined,
    comment: string | undefined,
    onEvent: (event: RunStreamEvent) => void,
  ): Promise<RunDetail> {
    return this.postRunStream(
      `/runs/${runId}/approvals/${approvalId}/stream`,
      JSON.stringify({ verdict, payload: payload ?? null, comment: comment ?? null }),
      onEvent,
    );
  }

  async resumeRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/resume`, {}, { timeout: CHAT_MESSAGE_TIMEOUT_MS });
    return data;
  }

  async resumeRunStream(runId: string, onEvent: (event: RunStreamEvent) => void): Promise<RunDetail> {
    return this.postRunStream(`/runs/${runId}/resume/stream`, '{}', onEvent);
  }

  async retryRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/retry`, {}, { timeout: CHAT_MESSAGE_TIMEOUT_MS });
    return data;
  }

  async retryRunStream(runId: string, onEvent: (event: RunStreamEvent) => void): Promise<RunDetail> {
    return this.postRunStream(`/runs/${runId}/retry/stream`, '{}', onEvent);
  }

  async abortRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/abort`, {});
    return data;
  }

  async pauseRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/pause`, {}, { timeout: CHAT_MESSAGE_TIMEOUT_MS });
    return data;
  }

  async closeRun(runId: string): Promise<RunDetail> {
    const { data } = await this.api.post(`/runs/${runId}/close`, {});
    return data;
  }

  async sendRunMessage(runId: string, text?: string, files?: File[]): Promise<RunDetail> {
    // Multipart: mensaje de la persona al ciclo suspendido, con adjuntos opcionales.
    // El interceptor quita application/json para que el body viaje de verdad
    // como FormData (si no, `text` llega vacío al Form() de FastAPI).
    const form = new FormData();
    const trimmed = (text ?? '').trim();
    if (trimmed) form.append('text', trimmed);
    (files ?? []).forEach((f) => form.append('files', f, f.name));
    const { data } = await this.api.post(`/runs/${runId}/messages`, form, {
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data;
  }

  async sendRunMessageStream(
    runId: string,
    text: string | undefined,
    files: File[] | undefined,
    onEvent: (event: RunStreamEvent) => void,
  ): Promise<RunDetail> {
    const form = new FormData();
    const trimmed = (text ?? '').trim();
    if (trimmed) form.append('text', trimmed);
    (files ?? []).forEach((file) => form.append('files', file, file.name));
    return this.postRunStream(`/runs/${runId}/messages/stream`, form, onEvent, { json: false });
  }

  private async postRunStream(
    path: string,
    body: BodyInit,
    onEvent: (event: RunStreamEvent) => void,
    options: { json?: boolean } = {},
  ): Promise<RunDetail> {
    hydrateCsrfFromCookie();
    const headers: Record<string, string> = options.json === false ? {} : { 'Content-Type': 'application/json' };
    headers.Accept = 'text/event-stream';
    headers['Cache-Control'] = 'no-cache';
    addCsrfToHeaders(headers, 'POST');
    const timeout = createStreamTimeoutController();

    const doFetch = () =>
      fetch(`${API_URL}${path}`, {
        method: 'POST',
        headers,
        credentials: 'include',
        body,
        signal: timeout.signal,
      });

    try {
      let response = await doFetch();
      if (response.status === 401 || response.status === 403) {
        let detail: string | undefined;
        try {
          const errBody = (await response.clone().json()) as { detail?: string };
          detail = errBody.detail;
        } catch {
          detail = undefined;
        }
        if (response.status === 401 || isCsrfForbidden(response.status, detail)) {
          await refreshAccessToken();
          hydrateCsrfFromCookie();
          addCsrfToHeaders(headers, 'POST');
          response = await doFetch();
        }
      }
      if (!response.ok) {
        let message = `HTTP ${response.status}`;
        try {
          const errBody = (await response.json()) as { detail?: string };
          if (typeof errBody.detail === 'string' && errBody.detail.trim()) message = errBody.detail;
        } catch {
          // El detalle puede no ser JSON (p. ej. HTML de proxy).
        }
        throw new Error(message);
      }
      return this.consumeRunStream(response, onEvent, timeout.touch);
    } finally {
      timeout.dispose();
    }
  }

  private async consumeRunStream(
    response: Response,
    onEvent: (event: RunStreamEvent) => void,
    onActivity: () => void,
  ): Promise<RunDetail> {
    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('Stream no disponible');
    }

    const decoder = new TextDecoder();
    let buffer = '';
    let finalRun: RunDetail | null = null;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      onActivity();
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() ?? '';

      for (const block of blocks) {
        const line = block.trim();
        if (!line.startsWith('data: ')) continue;
        const event = JSON.parse(line.slice(6)) as RunStreamEvent;
        onActivity();
        onEvent(event);
        if (event.type === 'done') finalRun = event.run;
        if (event.type === 'error') throw new Error(event.message);
      }
    }

    if (!finalRun) {
      throw new Error('El ciclo terminó sin respuesta del agente.');
    }
    return finalRun;
  }

  async listConsultableAgents(): Promise<ConsultableAgent[]> {
    const { data } = await this.api.get('/inbox/agents');
    return data;
  }

  async createChatSession(agentSlug: string, inboxItemSlug?: string): Promise<ChatSession> {
    // Con agentes de muchas tools (Mini-yo) la sesión puede tardar más de 30 s.
    const { data } = await this.api.post('/inbox/sessions', {
      agent_slug: agentSlug,
      inbox_item_slug: inboxItemSlug ?? null,
    }, { timeout: 120_000 });
    return data;
  }

  async getChatUsage(sessionId: string): Promise<ChatUsage> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/usage`, { timeout: 30_000 });
    return data;
  }

  // ── CWP10 · Salas de discusión (enjambre + documento) ──
  async getSalaPreset(): Promise<SalaPreset> {
    const { data } = await this.api.get('/salas/preset');
    return data;
  }

  async createSala(body: {
    titulo?: string;
    moderador?: string;
    miembros?: string[];
    modo?: string;
    kit?: string;
  }): Promise<SalaRoom> {
    const { data } = await this.api.post('/salas', body, { timeout: 60_000 });
    return data.sala;
  }

  async listSalas(): Promise<SalaRoom[]> {
    const { data } = await this.api.get('/salas');
    return data.salas;
  }

  async getSala(roomId: string): Promise<SalaRoom> {
    const { data } = await this.api.get(`/salas/${roomId}`);
    return data.sala;
  }

  async getSalaFeed(roomId: string): Promise<SalaFeedItem[]> {
    const { data } = await this.api.get(`/salas/${roomId}/feed`);
    return data.mensajes;
  }

  async sendSalaMessage(roomId: string, texto: string, para?: string): Promise<void> {
    await this.api.post(`/salas/${roomId}/mensajes`, { texto, para: para ?? null });
  }

  async setSalaStatus(roomId: string, cerrada: boolean): Promise<SalaRoom> {
    const { data } = await this.api.post(`/salas/${roomId}/${cerrada ? 'cerrar' : 'reabrir'}`, {});
    return data.sala;
  }

  async setSalaMember(roomId: string, slug: string, activo: boolean): Promise<SalaRoom> {
    const { data } = await this.api.patch(`/salas/${roomId}/miembros/${slug}`, { activo });
    return data.sala;
  }

  // ── CWP10 · Agent Workspace (lienzo, pantallas MCP Apps, confirmación) ──
  async listWorkspaceArtifacts(sessionId: string): Promise<WorkspaceArtifact[]> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/artifacts`);
    return data;
  }

  async getWorkspaceArtifact(sessionId: string, artifactId: string): Promise<WorkspaceArtifact> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/artifacts/${artifactId}`);
    return data;
  }

  async createWorkspaceArtifact(sessionId: string, body: { title: string; kind?: string; content?: string }): Promise<WorkspaceArtifact> {
    const { data } = await this.api.post(`/inbox/sessions/${sessionId}/workspace/artifacts`, body);
    return data;
  }

  async updateWorkspaceArtifact(
    sessionId: string,
    artifactId: string,
    body: { content?: string; base_version: number; title?: string },
  ): Promise<WorkspaceArtifact> {
    const { data } = await this.api.put(`/inbox/sessions/${sessionId}/workspace/artifacts/${artifactId}`, body);
    return data;
  }

  async deleteWorkspaceArtifact(sessionId: string, artifactId: string): Promise<void> {
    await this.api.delete(`/inbox/sessions/${sessionId}/workspace/artifacts/${artifactId}`);
  }

  async createOfficeArtifact(
    sessionId: string,
    body: { kind?: string; file_id?: string; title?: string },
  ): Promise<WorkspaceArtifact> {
    const { data } = await this.api.post(`/inbox/sessions/${sessionId}/workspace/artifacts/office`, body);
    return data;
  }

  async getOfficeConfig(sessionId: string, artifactId: string): Promise<OfficeConfig> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/artifacts/${artifactId}/office`);
    return data;
  }

  async listDepartmentApps(): Promise<{ apps: DepartmentApp[]; can_approve: boolean; can_delete: boolean; user_id: string }> {
    const { data } = await this.api.get('/department-apps');
    return data;
  }

  async updateDepartmentAppPref(appId: string, fields: { favorite?: boolean; folder?: string | null }): Promise<void> {
    await this.api.put(`/department-apps/${appId}/pref`, fields);
  }

  async deleteDepartmentApp(appId: string): Promise<void> {
    await this.api.delete(`/department-apps/${appId}`);
  }

  async getDepartmentApp(appId: string): Promise<DepartmentApp | undefined> {
    const { apps } = await this.listDepartmentApps();
    return apps.find((a) => a.id === appId);
  }

  async createDepartmentApp(body: { session_id: string; name: string; kind: string; spec: Record<string, unknown> }): Promise<DepartmentApp> {
    const { data } = await this.api.post('/department-apps', body);
    return data;
  }

  async submitDepartmentApp(appId: string): Promise<DepartmentApp> {
    const { data } = await this.api.post(`/department-apps/${appId}/submit`, {});
    return data;
  }

  async decideDepartmentApp(appId: string, approve: boolean, note = ''): Promise<DepartmentApp> {
    const { data } = await this.api.post(`/department-apps/${appId}/${approve ? 'approve' : 'reject'}`, { note });
    return data;
  }

  async openDepartmentApp(appId: string): Promise<{ session_id: string | null; app: DepartmentApp }> {
    const { data } = await this.api.post(`/department-apps/${appId}/open`, {});
    return data;
  }

  async callAppTool(appId: string, tool: string, args: Record<string, unknown>): Promise<ToolCallOutcome> {
    const { data } = await this.api.post(
      `/department-apps/${appId}/tools/call`,
      { tool, arguments: args },
      { timeout: 180_000 },
    );
    return data;
  }

  async getArtifactCollabTicket(sessionId: string, artifactId: string): Promise<CollabTicket> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/artifacts/${artifactId}/collab`);
    return data;
  }

  async listWorkspaceApps(sessionId: string): Promise<WorkspaceApp[]> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/apps`);
    return data;
  }

  async getWorkspaceUiResource(sessionId: string, tool: string): Promise<UiResource> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/ui-resource`, {
      params: { tool },
      timeout: 60_000,
    });
    return data;
  }

  async callWorkspaceTool(sessionId: string, tool: string, args: Record<string, unknown>): Promise<ToolCallOutcome> {
    const { data } = await this.api.post(
      `/inbox/sessions/${sessionId}/workspace/tools/call`,
      { tool, arguments: args },
      { timeout: 180_000 },
    );
    return data;
  }

  async listWorkspaceActions(sessionId: string, status?: string): Promise<WorkspaceAction[]> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/workspace/actions`, { params: status ? { status } : {} });
    return data;
  }

  async confirmWorkspaceAction(sessionId: string, actionId: string): Promise<WorkspaceAction> {
    const { data } = await this.api.post(`/inbox/sessions/${sessionId}/workspace/actions/${actionId}/confirm`, {}, {
      timeout: 180_000,
    });
    return data;
  }

  async rejectWorkspaceAction(sessionId: string, actionId: string, reason = ''): Promise<WorkspaceAction> {
    const { data } = await this.api.post(`/inbox/sessions/${sessionId}/workspace/actions/${actionId}/reject`, { reason });
    return data;
  }

  async getChatSession(sessionId: string): Promise<ChatSession> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}`, { timeout: 120_000 });
    return data;
  }

  async sendChatMessage(sessionId: string, text: string): Promise<SendMessageResult> {
    const { data } = await this.api.post(`/inbox/sessions/${sessionId}/messages`, { text }, {
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    return data;
  }

  async downloadChatFile(sessionId: string, fileId: string, filename: string): Promise<void> {
    const { data } = await this.api.get(`/inbox/sessions/${sessionId}/files/${fileId}/download`, {
      responseType: 'blob',
      timeout: CHAT_MESSAGE_TIMEOUT_MS,
    });
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async sendChatMessageStream(
    sessionId: string,
    text: string,
    onEvent: (event: ChatStreamEvent) => void,
    files?: File[],
  ): Promise<SendMessageResult> {
    hydrateCsrfFromCookie();
    const hasFiles = Boolean(files && files.length > 0);
    const headers: Record<string, string> = hasFiles ? {} : { 'Content-Type': 'application/json' };
    addCsrfToHeaders(headers, 'POST');

    const timeout = createStreamTimeoutController();
    const buildBody = () => {
      if (!hasFiles) return JSON.stringify({ text });
      const form = new FormData();
      form.append('text', text);
      files?.forEach((file) => form.append('files', file, file.name));
      return form;
    };

    const runStream = async (): Promise<SendMessageResult> => {
      const response = await fetch(`${API_URL}/inbox/sessions/${sessionId}/messages/stream`, {
        method: 'POST',
        headers,
        credentials: 'include',
        body: buildBody(),
        signal: timeout.signal,
      });

      if (response.status === 401 || response.status === 403) {
        let detail: string | undefined;
        try {
          const body = (await response.clone().json()) as { detail?: string };
          detail = body.detail;
        } catch {
          detail = undefined;
        }
        if (response.status === 401 || isCsrfForbidden(response.status, detail)) {
          await refreshAccessToken();
          hydrateCsrfFromCookie();
          addCsrfToHeaders(headers, 'POST');
          const retry = await fetch(`${API_URL}/inbox/sessions/${sessionId}/messages/stream`, {
            method: 'POST',
            headers,
            credentials: 'include',
            body: buildBody(),
            signal: timeout.signal,
          });
          if (!retry.ok) {
            throw new Error(`HTTP ${retry.status}`);
          }
          return this.consumeChatStream(retry, onEvent, timeout.touch);
        }
      }

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      return this.consumeChatStream(response, onEvent, timeout.touch);
    };

    try {
      return await runStream();
    } finally {
      timeout.dispose();
    }
  }

  private async consumeChatStream(
    response: Response,
    onEvent: (event: ChatStreamEvent) => void,
    onActivity: () => void,
  ): Promise<SendMessageResult> {
    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('Stream no disponible');
    }

    const decoder = new TextDecoder();
    let buffer = '';
    let finalResult: SendMessageResult | null = null;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      onActivity();
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() ?? '';

      for (const block of blocks) {
        const line = block.trim();
        if (!line.startsWith('data: ')) continue;
        const event = JSON.parse(line.slice(6)) as ChatStreamEvent;
        onActivity();
        onEvent(event);
        if (event.type === 'done') {
          finalResult = {
            user_message: event.user_message,
            agent_message: event.agent_message,
            session: event.session,
          };
        }
        if (event.type === 'error') {
          throw new Error(event.message);
        }
      }
    }

    if (!finalResult) {
      throw new Error('La consulta terminó sin respuesta del agente.');
    }
    return finalResult;
  }

  // ─── Organización híbrida y procesos ───

  async getOrgMeta(): Promise<OrgMeta> {
    const { data } = await this.api.get('/org/meta');
    return data;
  }

  async getOrgOverview(): Promise<OrgOverview> {
    const { data } = await this.api.get('/org/overview');
    return data;
  }

  async getOrgChart(): Promise<OrgChart> {
    const { data } = await this.api.get('/org/chart');
    return data;
  }

  async createOrgUnit(payload: UnitPayload): Promise<{ id: string }> {
    const { data } = await this.api.post('/org/units', payload);
    return data;
  }

  async updateOrgUnit(id: string, payload: Partial<UnitPayload>): Promise<{ id: string }> {
    const { data } = await this.api.patch(`/org/units/${id}`, payload);
    return data;
  }

  async deleteOrgUnit(id: string): Promise<void> {
    await this.api.delete(`/org/units/${id}`);
  }

  async createOrgPosition(payload: PositionPayload): Promise<{ id: string }> {
    const { data } = await this.api.post('/org/positions', payload);
    return data;
  }

  async updateOrgPosition(id: string, payload: Partial<PositionPayload>): Promise<{ id: string }> {
    const { data } = await this.api.patch(`/org/positions/${id}`, payload);
    return data;
  }

  async deleteOrgPosition(id: string): Promise<void> {
    await this.api.delete(`/org/positions/${id}`);
  }

  async createOrgPerson(payload: PersonPayload): Promise<{ id: string }> {
    const { data } = await this.api.post('/org/people', payload);
    return data;
  }

  async updateOrgPerson(id: string, payload: Partial<PersonPayload>): Promise<{ id: string }> {
    const { data } = await this.api.patch(`/org/people/${id}`, payload);
    return data;
  }

  async deleteOrgPerson(id: string): Promise<void> {
    await this.api.delete(`/org/people/${id}`);
  }

  async listProcesses(): Promise<ProcessSummary[]> {
    const { data } = await this.api.get('/org/processes');
    return data;
  }

  async getProcess(id: string): Promise<ProcessDetail> {
    const { data } = await this.api.get(`/org/processes/${id}`);
    return data;
  }

  async getProcessLive(id: string, opts: { dias?: number; refrescar?: boolean } = {}): Promise<ProcessLive> {
    const { data } = await this.api.get(`/org/processes/${id}/live`, {
      params: { dias: opts.dias ?? 7, refrescar: opts.refrescar ?? false },
    });
    return data;
  }

  async createProcess(payload: ProcessPayload): Promise<ProcessDetail> {
    const { data } = await this.api.post('/org/processes', payload);
    return data;
  }

  async updateProcess(id: string, payload: ProcessPayload): Promise<ProcessDetail> {
    const { data } = await this.api.put(`/org/processes/${id}`, payload);
    return data;
  }

  async deleteProcess(id: string): Promise<void> {
    await this.api.delete(`/org/processes/${id}`);
  }

  async listAuditEvents(options: { limit?: number; chatErrorsOnly?: boolean } = {}): Promise<AuditEvent[]> {
    const { limit = 200, chatErrorsOnly = false } = options;
    const { data } = await this.api.get('/audit/events', {
      params: { limit, chat_errors_only: chatErrorsOnly },
    });
    return data;
  }
}

export const apiService = new ApiService();
