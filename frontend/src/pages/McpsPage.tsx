import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Box, Switch, Typography, FormControlLabel } from '@mui/material';
import HubIcon from '@mui/icons-material/Hub';
import AddIcon from '@mui/icons-material/Add';
import { apiService } from '../services/api';
import { McpPingResult, McpRuntime, McpServer, McpServerPayload } from '../types/platform';
import { useAuth } from '../contexts/AuthContext';
import {
  PageHeader,
  PageShell,
  PageContentSection,
  PageToolbar,
  KpiStrip,
  CorporateToolbarSearchField,
  ClearFiltersButton,
  RefreshButton,
  SkeletonLoader,
  CorporateButton,
  CorporateTextField,
  CorporateCallout,
} from '../components/ui';
import { CorporateDialog, CorporateConfirmDialog } from '../components/ui/dialog';
import { pageContentFlexAreaSx } from '../theme/surfaceStyles';
import { GOVERNANCE_QUESTION } from '../constants/mcpGovernance';
import type { McpTool } from '../types/platform';
import {
  McpServerSection,
  serverMatchesSearch,
  serverToolCount,
  serverUnclassifiedCount,
} from '../components/platform/McpServerSection';

type HealthMap = Record<string, McpPingResult | undefined>;
type LoadingMap = Record<string, string | undefined>;

const EMPTY_FORM: McpServerPayload = {
  slug: '',
  name: '',
  domain: '',
  host: '',
  port: 8101,
  path: '/sse',
  tls: false,
  enabled: true,
  simulated: false,
};

function slugify(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80);
}

export function McpsPage() {
  const { user, access } = useAuth();
  const canEdit = Boolean(user?.is_superadmin || user?.is_platform_admin || access?.permisos.admin);

  const [servers, setServers] = useState<McpServer[]>([]);
  const [runtime, setRuntime] = useState<McpRuntime | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [health, setHealth] = useState<HealthMap>({});
  const [actionLoading, setActionLoading] = useState<LoadingMap>({});

  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogMode, setDialogMode] = useState<'create' | 'edit'>('create');
  const [editSlug, setEditSlug] = useState('');
  const [form, setForm] = useState<McpServerPayload>(EMPTY_FORM);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<McpServer | null>(null);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const [list, rt] = await Promise.all([apiService.listMcpServers(), apiService.getMcpRuntime()]);
      setServers(list);
      setRuntime(rt);
    } catch {
      setError('No se pudo cargar los conectores MCP.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredServers = useMemo(() => servers.filter((s) => serverMatchesSearch(s, search)), [search, servers]);

  const setBusy = (slug: string, action?: string) => {
    setActionLoading((prev) => ({ ...prev, [slug]: action }));
  };

  const handlePing = async (server: McpServer) => {
    setBusy(server.slug, 'ping');
    try {
      const result = await apiService.pingMcpServer(server.slug);
      setHealth((prev) => ({ ...prev, [server.slug]: result }));
    } catch {
      setHealth((prev) => ({
        ...prev,
        [server.slug]: { ok: false, server: server.slug, error: 'Error de red' },
      }));
    } finally {
      setBusy(server.slug, undefined);
    }
  };

  const handleDiscover = async (server: McpServer) => {
    setBusy(server.slug, 'discover');
    try {
      const updated = await apiService.discoverMcpServerTools(server.slug);
      setServers((prev) => prev.map((s) => (s.slug === updated.slug ? updated : s)));
      setHealth((prev) => ({
        ...prev,
        [server.slug]: {
          ok: true,
          server: server.slug,
          tools: updated.tools.map((t) => t.name),
        },
      }));
    } catch (err: unknown) {
      const msg =
        err && typeof err === 'object' && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null;
      setError(typeof msg === 'string' ? msg : `No se pudo descubrir tools de ${server.name}.`);
    } finally {
      setBusy(server.slug, undefined);
    }
  };

  const handleToggle = async (server: McpServer, enabled: boolean) => {
    setBusy(server.slug, 'toggle');
    try {
      const updated = await apiService.toggleMcpServer(server.slug, enabled);
      setServers((prev) => prev.map((s) => (s.slug === updated.slug ? updated : s)));
    } catch {
      setError(`No se pudo ${enabled ? 'activar' : 'desactivar'} ${server.name}.`);
    } finally {
      setBusy(server.slug, undefined);
    }
  };

  const openCreate = () => {
    setDialogMode('create');
    setEditSlug('');
    setForm({ ...EMPTY_FORM, host: runtime?.default_host || 'host.docker.internal' });
    setFormError('');
    setDialogOpen(true);
  };

  const openEdit = (server: McpServer) => {
    setDialogMode('edit');
    setEditSlug(server.slug);
    setForm({
      slug: server.slug,
      name: server.name,
      domain: server.domain || '',
      accent: server.accent || '',
      host: server.host || '',
      port: server.port ?? undefined,
      path: server.path || '/sse',
      tls: server.tls,
      enabled: server.enabled,
      simulated: server.simulated,
    });
    setFormError('');
    setDialogOpen(true);
  };

  const handleSave = async () => {
    setFormError('');
    if (!form.name.trim()) {
      setFormError('El nombre es obligatorio.');
      return;
    }
    const slug = dialogMode === 'create' ? (form.slug.trim() || slugify(form.name)) : editSlug;
    if (!slug) {
      setFormError('El slug es obligatorio.');
      return;
    }
    if (!form.host?.trim()) {
      setFormError('El host es obligatorio.');
      return;
    }
    if (!form.port) {
      setFormError('El puerto es obligatorio.');
      return;
    }

    try {
      setSaving(true);
      if (dialogMode === 'create') {
        const created = await apiService.createMcpServer({ ...form, slug });
        setServers((prev) => [...prev, created].sort((a, b) => a.name.localeCompare(b.name)));
      } else {
        const { slug: _s, ...patch } = form;
        const updated = await apiService.updateMcpServer(editSlug, patch);
        setServers((prev) => prev.map((s) => (s.slug === updated.slug ? updated : s)));
      }
      setDialogOpen(false);
      const rt = await apiService.getMcpRuntime();
      setRuntime(rt);
    } catch (err: unknown) {
      const msg =
        err && typeof err === 'object' && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null;
      setFormError(typeof msg === 'string' ? msg : 'No se pudo guardar el conector.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      setSaving(true);
      await apiService.deleteMcpServer(deleteTarget.slug);
      setServers((prev) => prev.filter((s) => s.slug !== deleteTarget.slug));
      setDeleteTarget(null);
      const rt = await apiService.getMcpRuntime();
      setRuntime(rt);
    } catch (err: unknown) {
      const msg =
        err && typeof err === 'object' && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null;
      setError(typeof msg === 'string' ? msg : 'No se pudo eliminar el conector.');
    } finally {
      setSaving(false);
    }
  };

  const applyGovernanceUpdates = (
    serverSlug: string,
    updates: Array<{ slug: string; governance: string }>,
  ) => {
    const bySlug = new Map(updates.map((item) => [item.slug, item.governance]));
    setServers((prev) => {
      const next = prev.map((s) => {
        if (s.slug !== serverSlug) return s;
        const tools = s.tools.map((t) =>
          bySlug.has(t.slug) ? { ...t, governance: bySlug.get(t.slug) as string } : t,
        );
        return { ...s, tools };
      });
      setRuntime((rt) =>
        rt
          ? { ...rt, tools_unclassified: next.reduce((n, s) => n + serverUnclassifiedCount(s), 0) }
          : rt,
      );
      return next;
    });
  };

  const handleClassify = async (server: McpServer, tool: McpTool, governance: string) => {
    try {
      const updated = await apiService.updateMcpToolGovernance(server.slug, tool.slug, governance);
      applyGovernanceUpdates(server.slug, [{ slug: tool.slug, governance: updated.governance }]);
    } catch {
      setError(`No se pudo clasificar «${tool.name}».`);
    }
  };

  const handleClassifyMany = async (
    server: McpServer,
    items: Array<{ slug: string; governance: string }>,
  ): Promise<boolean> => {
    if (!items.length) return true;
    try {
      const result = await apiService.updateMcpToolsGovernance(server.slug, items);
      applyGovernanceUpdates(
        server.slug,
        result.tools.map((t) => ({ slug: t.slug, governance: t.governance })),
      );
      return true;
    } catch {
      setError(`No se pudieron clasificar ${items.length} tools de ${server.name}.`);
      return false;
    }
  };

  const unclassifiedTotal =
    runtime?.tools_unclassified ?? servers.reduce((n, s) => n + serverUnclassifiedCount(s), 0);

  const kpiMode = runtime?.live_enabled ? 'Live' : 'Demo';
  const kpiModeExtra = runtime?.live_enabled
    ? [`${runtime.servers_active} activos`]
    : ['MCP_LIVE_ENABLED=false · tools MCP desactivadas'];

  return (
    <PageShell fullHeight>
      <PageHeader
        title="Conectores MCP"
        subtitle="Registra servidores MCP (SSE), descubre tools automáticamente y comprueba su conectividad antes de usarlos en el agente."
        actions={
          canEdit ? (
            <CorporateButton colorVariant="primary" size="small" startIcon={<AddIcon />} onClick={openCreate}>
              Añadir conector
            </CorporateButton>
          ) : null
        }
        toolbar={
          <PageToolbar>
            <CorporateToolbarSearchField
              value={search}
              onChange={setSearch}
              placeholder="Buscar servidores o tools…"
            />
            <ClearFiltersButton visible={Boolean(search.trim())} onClick={() => setSearch('')} />
            <RefreshButton onClick={loadData} disabled={loading} />
          </PageToolbar>
        }
      />

      {error && (
        <Alert severity="error" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      {runtime && !runtime.live_enabled && (
        <CorporateCallout variant="warning" sx={{ mb: 2, flexShrink: 0 }}>
          Las tools MCP están <strong>desactivadas</strong> (<code>MCP_LIVE_ENABLED=false</code>). Mario sigue
          respondiendo con Azure OpenAI, pero sin datos reales de SQL. Activa live en <code>kiril/.env</code> y
          reinicia el backend.
        </CorporateCallout>
      )}

      <CorporateCallout variant="info" sx={{ mb: 2, flexShrink: 0 }}>
        Dos preguntas al clasificar: ¿modifica algo? (lectura vs escritura interna / efecto externo) y{' '}
        <strong>{GOVERNANCE_QUESTION}</strong> Si la respuesta es sí, márcala efecto externo: en modo prueba
        va en seco. La escritura interna se ejecuta también en el ensayo (el tubo y el stock tienen que salir).
        En el conector puedes filtrar las sin clasificar, seleccionar un lote o{' '}
        <strong>aplicar sugerencias</strong> (get/list/search → lectura; Excel y renombrado → escritura;
        depósito → efecto externo) y corregir después las excepciones.
      </CorporateCallout>

      <KpiStrip
        layout="grid"
        md={3}
        items={[
          { value: runtime?.servers_total ?? servers.length, label: 'Servidores MCP' },
          { value: runtime?.tools_total ?? servers.reduce((n, s) => n + serverToolCount(s), 0), label: 'Tools registradas' },
          {
            value: unclassifiedTotal,
            label: 'Sin clasificar',
            extras: unclassifiedTotal
              ? ['no se ofrecen al modelo hasta clasificarlas']
              : ['todas las tools tienen gobierno'],
            intent: unclassifiedTotal ? 'warning' : 'success',
          },
          {
            value: kpiMode,
            label: 'Modo inbox',
            extras: kpiModeExtra,
            intent: runtime?.live_enabled ? 'success' : 'warning',
          },
          {
            value: runtime?.servers_simulated ?? servers.filter((s) => s.simulated).length,
            label: 'Sin sync',
            extras: ['conectores aún simulados'],
          },
        ]}
      />

      <Box sx={{ ...pageContentFlexAreaSx, overflow: 'auto' }}>
        {loading ? (
          <SkeletonLoader variant="card" count={2} />
        ) : filteredServers.length === 0 ? (
          <PageContentSection>
            <Box sx={{ py: 4, textAlign: 'center' }}>
              <HubIcon sx={{ fontSize: 40, color: 'text.secondary', mb: 1 }} />
              <Typography color="text.secondary" sx={{ mb: 2 }}>
                {search.trim() ? 'Sin conectores para los filtros aplicados.' : 'No hay conectores MCP registrados.'}
              </Typography>
              {canEdit && !search.trim() ? (
                <CorporateButton colorVariant="primary" startIcon={<AddIcon />} onClick={openCreate}>
                  Añadir conector
                </CorporateButton>
              ) : null}
            </Box>
          </PageContentSection>
        ) : (
          filteredServers.map((s) => (
            <McpServerSection
              key={s.slug}
              server={s}
              canEdit={canEdit}
              search={search}
              ping={health[s.slug]}
              busy={actionLoading[s.slug]}
              defaultExpanded={Boolean(search.trim()) && filteredServers.length === 1}
              onPing={handlePing}
              onDiscover={handleDiscover}
              onToggle={handleToggle}
              onEdit={openEdit}
              onDelete={setDeleteTarget}
              onClassify={handleClassify}
              onClassifyMany={handleClassifyMany}
            />
          ))
        )}
      </Box>

      <CorporateDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title={dialogMode === 'create' ? 'Añadir conector MCP' : 'Editar conector MCP'}
        maxWidth="sm"
        actions={
          <>
            <CorporateButton colorVariant="cancel" onClick={() => setDialogOpen(false)} disabled={saving}>
              Cancelar
            </CorporateButton>
            <CorporateButton colorVariant="primary" onClick={handleSave} loading={saving}>
              Guardar
            </CorporateButton>
          </>
        }
      >
        {formError && <Alert severity="error" sx={{ mb: 2 }}>{formError}</Alert>}
        <CorporateTextField
          label="Nombre"
          fullWidth
          value={form.name}
          onChange={(e) => {
            const name = e.target.value;
            setForm((f) => ({
              ...f,
              name,
              slug: dialogMode === 'create' && (!f.slug || f.slug === slugify(f.name)) ? slugify(name) : f.slug,
            }));
          }}
          sx={{ mb: 2 }}
        />
        {dialogMode === 'create' ? (
          <CorporateTextField
            label="Slug"
            fullWidth
            value={form.slug}
            onChange={(e) => setForm((f) => ({ ...f, slug: slugify(e.target.value) }))}
            helperText="Identificador único (minúsculas y guiones)"
            sx={{ mb: 2 }}
          />
        ) : null}
        <CorporateTextField
          label="Dominio / descripción"
          fullWidth
          value={form.domain || ''}
          onChange={(e) => setForm((f) => ({ ...f, domain: e.target.value }))}
          sx={{ mb: 2 }}
        />
        <Box sx={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 2, mb: 2 }}>
          <CorporateTextField
            label="Host"
            fullWidth
            value={form.host || ''}
            onChange={(e) => setForm((f) => ({ ...f, host: e.target.value }))}
          />
          <CorporateTextField
            label="Puerto"
            type="number"
            fullWidth
            value={form.port ?? ''}
            onChange={(e) => setForm((f) => ({ ...f, port: Number(e.target.value) || undefined }))}
          />
        </Box>
        <CorporateTextField
          label="Ruta SSE"
          fullWidth
          value={form.path || '/sse'}
          onChange={(e) => setForm((f) => ({ ...f, path: e.target.value }))}
          sx={{ mb: 2 }}
        />
        <FormControlLabel
          control={<Switch checked={Boolean(form.tls)} onChange={(_, v) => setForm((f) => ({ ...f, tls: v }))} />}
          label="TLS (HTTPS)"
        />
        <FormControlLabel
          control={
            <Switch
              checked={form.enabled !== false}
              onChange={(_, v) => setForm((f) => ({ ...f, enabled: v }))}
            />
          }
          label="Activo en plataforma"
        />
      </CorporateDialog>

      <CorporateConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Eliminar conector MCP"
        confirmLabel="Eliminar"
        onConfirm={handleDelete}
        loading={saving}
        intent="delete"
      >
        ¿Eliminar <strong>{deleteTarget?.name}</strong>? Se borrarán también sus tools del catálogo.
      </CorporateConfirmDialog>
    </PageShell>
  );
}
