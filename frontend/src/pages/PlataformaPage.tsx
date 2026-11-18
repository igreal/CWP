import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  IconButton,
  MenuItem,
  Paper,
  Switch,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { KpiStrip, PageHeader, PageShell } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import {
  AdminTenant,
  LlmModel,
  LlmPreset,
  LlmProviderInfo,
  PlanInfo,
  PlatformSummary,
  TENANT_STATUS_LABEL,
  Template,
  formatEuros,
  formatTokens,
  platformApi,
} from '../services/platformApi';
import { errorMessage } from '../utils/errorMessage';
import { PackagesSection } from '../components/platform/PackagesSection';
import { QuotasSection } from '../components/platform/QuotasSection';

type Section = 'empresas' | 'paquetes' | 'runtime' | 'planes' | 'ia';

export function PlataformaPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const section = (params.get('seccion') as Section) || 'empresas';
  const [error, setError] = useState('');

  if (!user?.is_platform_operator) {
    return (
      <PageShell>
        <Alert severity="warning">Solo el operador de la plataforma puede ver esta sección.</Alert>
      </PageShell>
    );
  }

  return (
    <PageShell>
      <PageHeader eyebrow="Operador" title="Plataforma" subtitle="Empresas clientes, paquetes .cwpkg, runtime 24/7, planes de suscripción y proveedores de IA." />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      <Tabs value={section} onChange={(_, v) => setParams({ seccion: v })} sx={{ mb: 3, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="empresas" label="Empresas" />
        <Tab value="paquetes" label="Paquetes .cwpkg" />
        <Tab value="runtime" label="Runtime 24/7" />
        <Tab value="planes" label="Planes" />
        <Tab value="ia" label="Proveedores de IA" />
      </Tabs>
      {section === 'empresas' ? (
        <EmpresasSection onError={setError} />
      ) : section === 'paquetes' ? (
        <PackagesSection onError={setError} />
      ) : section === 'runtime' ? (
        <QuotasSection onError={setError} />
      ) : section === 'planes' ? (
        <PlanesSection onError={setError} />
      ) : (
        <IaSection onError={setError} />
      )}
    </PageShell>
  );
}

// ─────────────────────────── Empresas ───────────────────────────

function EmpresasSection({ onError }: { onError: (m: string) => void }) {
  const [rows, setRows] = useState<AdminTenant[] | null>(null);
  const [summary, setSummary] = useState<PlatformSummary | null>(null);
  const [plans, setPlans] = useState<PlanInfo[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [editing, setEditing] = useState<AdminTenant | null>(null);
  const [creating, setCreating] = useState(false);

  const reload = useCallback(() => {
    platformApi.tenants().then(setRows).catch((e) => onError(errorMessage(e)));
    platformApi.summary().then(setSummary).catch(() => undefined);
  }, [onError]);

  useEffect(() => {
    reload();
    platformApi.adminPlans().then(setPlans).catch(() => undefined);
    platformApi.adminTemplates().then(setTemplates).catch(() => undefined);
  }, [reload]);

  const byStatus = summary?.empresas_por_estado || {};

  return (
    <>
      {summary && (
        <Box sx={{ mb: 3 }}>
          <KpiStrip
            items={[
              { label: 'Empresas', value: String(summary.empresas) },
              { label: 'Activas', value: String(byStatus.active || 0) },
              { label: 'En prueba', value: String(byStatus.trial || 0) },
              { label: 'Ingresos mensuales (MRR)', value: formatEuros(summary.mrr_cents) },
            ]}
          />
        </Box>
      )}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1 }}>
        <Button variant="contained" onClick={() => setCreating(true)}>
          Nueva empresa
        </Button>
      </Box>
      {!rows ? (
        <CircularProgress />
      ) : (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Empresa</TableCell>
                <TableCell>Estado</TableCell>
                <TableCell>Plan</TableCell>
                <TableCell align="right">Usuarios</TableCell>
                <TableCell align="right">Tokens este mes</TableCell>
                <TableCell>Modelo IA</TableCell>
                <TableCell>Alta</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((t) => (
                <TableRow key={t.id} hover sx={{ cursor: 'pointer' }} onClick={() => setEditing(t)}>
                  <TableCell>
                    <Typography variant="body2" fontWeight={600}>
                      {t.nombre}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {t.slug}
                    </Typography>
                  </TableCell>
                  <TableCell>
                    <Chip size="small" label={TENANT_STATUS_LABEL[t.estado] || t.estado} color={t.estado === 'active' ? 'success' : t.estado === 'trial' ? 'info' : t.estado === 'past_due' ? 'warning' : 'default'} />
                  </TableCell>
                  <TableCell>{t.plan_nombre || '—'}</TableCell>
                  <TableCell align="right">{t.usuarios}</TableCell>
                  <TableCell align="right">{formatTokens(t.tokens_mes)}</TableCell>
                  <TableCell>{t.ia_modelo || 'automático'}</TableCell>
                  <TableCell>{t.creada ? new Date(t.creada).toLocaleDateString('es-ES') : '—'}</TableCell>
                  <TableCell onClick={(e) => e.stopPropagation()}>
                    <Tooltip title="Abrir su consola">
                      <IconButton size="small" href={t.url} target="_blank" rel="noopener">
                        <OpenInNewIcon fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
      {editing && (
        <TenantDialog
          tenant={editing}
          plans={plans}
          templates={templates}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
          onError={onError}
        />
      )}
      {creating && (
        <CreateTenantDialog
          plans={plans}
          templates={templates}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            reload();
          }}
          onError={onError}
        />
      )}
    </>
  );
}

function TenantDialog({
  tenant,
  plans,
  templates,
  onClose,
  onSaved,
  onError,
}: {
  tenant: AdminTenant;
  plans: PlanInfo[];
  templates: Template[];
  onClose: () => void;
  onSaved: () => void;
  onError: (m: string) => void;
}) {
  const [form, setForm] = useState({
    nombre: tenant.nombre,
    estado: tenant.estado,
    plan: tenant.plan || '',
    prueba_hasta: tenant.prueba_hasta ? tenant.prueba_hasta.slice(0, 10) : '',
    ia_modelo: tenant.ia_modelo || '',
  });
  const [kit, setKit] = useState('');
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      await platformApi.patchTenant(tenant.id, {
        nombre: form.nombre,
        estado: form.estado,
        plan: form.plan || undefined,
        prueba_hasta: form.prueba_hasta || undefined,
        ia_modelo: form.ia_modelo,
      });
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  const applyKit = async () => {
    if (!kit || !window.confirm('La plantilla SUSTITUYE la organización, agentes, skills y conocimiento de esta empresa. ¿Seguir?')) return;
    setBusy(true);
    try {
      await platformApi.applyTemplate(tenant.id, kit);
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>{tenant.nombre}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <TextField size="small" label="Nombre" value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
        <TextField select size="small" label="Estado" value={form.estado} onChange={(e) => setForm({ ...form, estado: e.target.value })}>
          {Object.entries(TENANT_STATUS_LABEL).map(([k, v]) => (
            <MenuItem key={k} value={k}>
              {v}
            </MenuItem>
          ))}
        </TextField>
        <TextField select size="small" label="Plan" value={form.plan} onChange={(e) => setForm({ ...form, plan: e.target.value })}>
          <MenuItem value="">
            <em>Sin plan (sin límites)</em>
          </MenuItem>
          {plans.map((p) => (
            <MenuItem key={p.code} value={p.code}>
              {p.name} · {formatEuros(p.price_month_cents, p.currency)}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          size="small"
          type="date"
          label="Fin de la prueba"
          InputLabelProps={{ shrink: true }}
          value={form.prueba_hasta}
          onChange={(e) => setForm({ ...form, prueba_hasta: e.target.value })}
        />
        <TextField
          size="small"
          label="Modelo de IA (proveedor:modelo)"
          value={form.ia_modelo}
          onChange={(e) => setForm({ ...form, ia_modelo: e.target.value })}
          helperText="Vacío = el predeterminado de la plataforma."
        />
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', pt: 1, borderTop: 1, borderColor: 'divider' }}>
          <TextField select size="small" label="Cargar plantilla de empresa" value={kit} onChange={(e) => setKit(e.target.value)} sx={{ flex: 1 }}>
            {templates.filter((t) => t.code).map((t) => (
              <MenuItem key={t.code} value={t.code}>
                {t.name}
              </MenuItem>
            ))}
          </TextField>
          <Button color="warning" onClick={applyKit} disabled={!kit || busy}>
            Aplicar
          </Button>
        </Box>
        {tenant.cliente_stripe && (
          <Typography variant="caption" color="text.secondary">
            Cliente Stripe: {tenant.cliente_stripe} · suscripción {tenant.suscripcion || '—'}
          </Typography>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CreateTenantDialog({
  plans,
  templates,
  onClose,
  onSaved,
  onError,
}: {
  plans: PlanInfo[];
  templates: Template[];
  onClose: () => void;
  onSaved: () => void;
  onError: (m: string) => void;
}) {
  const [form, setForm] = useState({ slug: '', nombre: '', plan: '', propietario_email: '', propietario_password: '', plantilla: '' });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await platformApi.createTenant({
        slug: form.slug.trim().toLowerCase(),
        nombre: form.nombre.trim(),
        plan: form.plan || undefined,
        propietario_email: form.propietario_email.trim() || undefined,
        propietario_password: form.propietario_password || undefined,
        plantilla: form.plantilla || undefined,
      });
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };
  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>Nueva empresa</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <TextField size="small" label="Nombre" value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
        <TextField
          size="small"
          label="Subdominio"
          value={form.slug}
          onChange={(e) => setForm({ ...form, slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') })}
        />
        <TextField select size="small" label="Plan" value={form.plan} onChange={(e) => setForm({ ...form, plan: e.target.value })}>
          <MenuItem value="">
            <em>Sin plan (sin límites)</em>
          </MenuItem>
          {plans.map((p) => (
            <MenuItem key={p.code} value={p.code}>
              {p.name}
            </MenuItem>
          ))}
        </TextField>
        <TextField size="small" label="Email del responsable" value={form.propietario_email} onChange={(e) => setForm({ ...form, propietario_email: e.target.value })} />
        <TextField
          size="small"
          type="password"
          label="Contraseña inicial"
          value={form.propietario_password}
          onChange={(e) => setForm({ ...form, propietario_password: e.target.value })}
          helperText="Si el email ya tiene cuenta, se añade a la empresa con su contraseña actual."
        />
        <TextField select size="small" label="Plantilla" value={form.plantilla} onChange={(e) => setForm({ ...form, plantilla: e.target.value })}>
          {templates.map((t) => (
            <MenuItem key={t.code || 'vacia'} value={t.code}>
              {t.name}
            </MenuItem>
          ))}
        </TextField>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || form.slug.length < 3 || form.nombre.trim().length < 2}>
          {busy ? 'Creando…' : 'Crear'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── Planes ───────────────────────────

const EMPTY_PLAN: PlanInfo = {
  id: '',
  code: '',
  name: '',
  description: '',
  price_month_cents: 0,
  currency: 'EUR',
  trial_days: 14,
  max_users: null,
  max_agents: null,
  monthly_tokens: null,
  allowed_models: ['*'],
  features: {},
  is_public: true,
  active: true,
  sort_order: 0,
};

function PlanesSection({ onError }: { onError: (m: string) => void }) {
  const [plans, setPlans] = useState<PlanInfo[] | null>(null);
  const [editing, setEditing] = useState<PlanInfo | null>(null);
  const reload = useCallback(() => {
    platformApi.adminPlans().then(setPlans).catch((e) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(reload, [reload]);

  const sync = async (code: string) => {
    try {
      await platformApi.syncPlanStripe(code);
      reload();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  if (!plans) return <CircularProgress />;
  return (
    <>
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1 }}>
        <Button variant="contained" onClick={() => setEditing({ ...EMPTY_PLAN })}>
          Nuevo plan
        </Button>
      </Box>
      <Paper variant="outlined">
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Plan</TableCell>
              <TableCell align="right">Precio/mes</TableCell>
              <TableCell align="right">Prueba</TableCell>
              <TableCell align="right">Usuarios</TableCell>
              <TableCell align="right">Agentes</TableCell>
              <TableCell align="right">Tokens/mes</TableCell>
              <TableCell>Modelos</TableCell>
              <TableCell>Stripe</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {plans.map((p) => (
              <TableRow key={p.code} hover sx={{ cursor: 'pointer', opacity: p.active ? 1 : 0.5 }} onClick={() => setEditing(p)}>
                <TableCell>
                  <Typography variant="body2" fontWeight={600}>
                    {p.name}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {p.code}
                    {!p.is_public && ' · privado'}
                  </Typography>
                </TableCell>
                <TableCell align="right">{formatEuros(p.price_month_cents, p.currency)}</TableCell>
                <TableCell align="right">{p.trial_days} d</TableCell>
                <TableCell align="right">{p.max_users ?? '∞'}</TableCell>
                <TableCell align="right">{p.max_agents ?? '∞'}</TableCell>
                <TableCell align="right">{formatTokens(p.monthly_tokens)}</TableCell>
                <TableCell>
                  <Typography variant="caption">{p.allowed_models.join(', ') || 'ninguno'}</Typography>
                </TableCell>
                <TableCell onClick={(e) => e.stopPropagation()}>
                  {p.stripe_price_id ? (
                    <Chip size="small" label="Sincronizado" color="success" />
                  ) : p.price_month_cents > 0 ? (
                    <Button size="small" onClick={() => sync(p.code)}>
                      Crear precio
                    </Button>
                  ) : (
                    '—'
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Paper>
      {editing && (
        <PlanDialog
          plan={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
          onError={onError}
        />
      )}
    </>
  );
}

function numOrNull(v: string): number | null {
  const n = parseInt(v, 10);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function PlanDialog({ plan, onClose, onSaved, onError }: { plan: PlanInfo; onClose: () => void; onSaved: () => void; onError: (m: string) => void }) {
  const [p, setP] = useState({
    ...plan,
    price: String(plan.price_month_cents / 100),
    models: plan.allowed_models.join(', '),
    users: plan.max_users ? String(plan.max_users) : '',
    agents: plan.max_agents ? String(plan.max_agents) : '',
    tokens: plan.monthly_tokens ? String(plan.monthly_tokens) : '',
  });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await platformApi.upsertPlan({
        code: p.code.trim(),
        name: p.name.trim(),
        description: p.description || null,
        price_month_cents: Math.round(parseFloat(p.price.replace(',', '.') || '0') * 100),
        currency: p.currency,
        trial_days: p.trial_days,
        max_users: numOrNull(p.users),
        max_agents: numOrNull(p.agents),
        monthly_tokens: numOrNull(p.tokens),
        allowed_models: p.models.split(',').map((s) => s.trim()).filter(Boolean),
        is_public: p.is_public,
        active: p.active,
        sort_order: p.sort_order,
      });
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };
  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="sm" fullWidth>
      <DialogTitle>{plan.code ? `Plan ${plan.name}` : 'Nuevo plan'}</DialogTitle>
      <DialogContent sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2, pt: '12px !important' }}>
        <TextField size="small" label="Código" value={p.code} disabled={!!plan.code} onChange={(e) => setP({ ...p, code: e.target.value })} />
        <TextField size="small" label="Nombre" value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} />
        <TextField size="small" label="Descripción" value={p.description || ''} onChange={(e) => setP({ ...p, description: e.target.value })} sx={{ gridColumn: '1 / -1' }} />
        <TextField size="small" label="Precio al mes (€)" value={p.price} onChange={(e) => setP({ ...p, price: e.target.value })} helperText="Cambiar el precio crea un precio nuevo en Stripe." />
        <TextField size="small" type="number" label="Días de prueba" value={p.trial_days} onChange={(e) => setP({ ...p, trial_days: parseInt(e.target.value || '0', 10) })} />
        <TextField size="small" label="Máx. usuarios" value={p.users} onChange={(e) => setP({ ...p, users: e.target.value })} helperText="Vacío = sin límite" />
        <TextField size="small" label="Máx. agentes" value={p.agents} onChange={(e) => setP({ ...p, agents: e.target.value })} helperText="Vacío = sin límite" />
        <TextField size="small" label="Tokens de IA al mes" value={p.tokens} onChange={(e) => setP({ ...p, tokens: e.target.value })} helperText="Vacío = sin límite" />
        <TextField size="small" type="number" label="Orden" value={p.sort_order} onChange={(e) => setP({ ...p, sort_order: parseInt(e.target.value || '0', 10) })} />
        <TextField
          size="small"
          label="Modelos permitidos"
          value={p.models}
          onChange={(e) => setP({ ...p, models: e.target.value })}
          sx={{ gridColumn: '1 / -1' }}
          helperText="Patrones separados por comas: * (todos), local:*, openai:gpt-4.1-mini, gemini:*"
        />
        <FormControlLabel control={<Switch checked={p.is_public} onChange={(e) => setP({ ...p, is_public: e.target.checked })} />} label="Visible en la web" />
        <FormControlLabel control={<Switch checked={p.active} onChange={(e) => setP({ ...p, active: e.target.checked })} />} label="Activo" />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || !p.code.trim() || !p.name.trim()}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── Proveedores de IA ───────────────────────────

function IaSection({ onError }: { onError: (m: string) => void }) {
  const [providers, setProviders] = useState<LlmProviderInfo[] | null>(null);
  const [presets, setPresets] = useState<LlmPreset[]>([]);
  const [editing, setEditing] = useState<(LlmProviderInfo & { api_key?: string }) | null>(null);
  const [tests, setTests] = useState<Record<string, Record<string, unknown> | 'loading'>>({});

  const reload = useCallback(() => {
    platformApi.providers().then(setProviders).catch((e) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => {
    reload();
    platformApi.presets().then(setPresets).catch(() => undefined);
  }, [reload]);

  const fromPreset = (code: string) => {
    const pr = presets.find((x) => x.preset === code);
    if (!pr) return;
    setEditing({
      slug: code,
      name: pr.name,
      kind: pr.kind,
      preset: code,
      base_url: pr.base_url,
      models: pr.models,
      enabled: true,
      is_default: !providers?.length,
      api_key: '',
    });
  };

  const test = async (slug: string) => {
    setTests((t) => ({ ...t, [slug]: 'loading' }));
    try {
      const r = await platformApi.pingProvider(slug);
      setTests((t) => ({ ...t, [slug]: r }));
    } catch (e) {
      setTests((t) => ({ ...t, [slug]: { ok: false, error: errorMessage(e) } }));
    }
  };

  const remove = async (slug: string) => {
    if (!window.confirm(`¿Eliminar el proveedor ${slug}? Las empresas que lo usen pasarán al predeterminado.`)) return;
    try {
      await platformApi.deleteProvider(slug);
      reload();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  if (!providers) return <CircularProgress />;
  return (
    <>
      <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end', mb: 2, flexWrap: 'wrap' }}>
        <TextField select size="small" label="Añadir proveedor" value="" onChange={(e) => fromPreset(e.target.value)} sx={{ minWidth: 280 }}>
          {presets.map((p) => (
            <MenuItem key={p.preset} value={p.preset}>
              {p.name}
            </MenuItem>
          ))}
        </TextField>
      </Box>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Las claves de API son de la plataforma (cifradas); las empresas eligen modelo entre los que permita su plan y
        su consumo se descuenta de la cuota de tokens. El proveedor marcado como predeterminado es el que usan las
        empresas que no eligen modelo.
      </Typography>
      {providers.map((p) => {
        const t = tests[p.slug];
        return (
          <Paper key={p.slug} variant="outlined" sx={{ p: 2, mb: 2, opacity: p.enabled ? 1 : 0.6 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
              <Typography fontWeight={600}>{p.name}</Typography>
              <Chip size="small" variant="outlined" label={p.slug} />
              {p.is_default && <Chip size="small" color="primary" label="Predeterminado" />}
              {!p.enabled && <Chip size="small" label="Desactivado" />}
              <Box sx={{ flex: 1 }} />
              <Button size="small" onClick={() => test(p.slug)} disabled={t === 'loading'}>
                Probar
              </Button>
              <Button size="small" onClick={() => setEditing({ ...p, api_key: '' })}>
                Editar
              </Button>
              <IconButton size="small" onClick={() => remove(p.slug)}>
                <DeleteOutlineIcon fontSize="small" />
              </IconButton>
            </Box>
            <Typography variant="caption" color="text.secondary" component="div">
              {p.base_url} · clave {p.api_key || 'sin clave'}
            </Typography>
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mt: 1 }}>
              {p.models.map((m) => (
                <Chip key={m.id} size="small" label={`${p.slug}:${m.id}`} />
              ))}
            </Box>
            {t && t !== 'loading' && (
              <Alert severity={t.ok ? 'success' : 'error'} sx={{ mt: 1 }}>
                {t.ok ? `Responde (${String(t.model)}): ${String(t.reply || 'ok')}` : String(t.error)}
              </Alert>
            )}
            {t === 'loading' && <CircularProgress size={18} sx={{ mt: 1 }} />}
          </Paper>
        );
      })}
      {editing && (
        <ProviderDialog
          provider={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
          onError={onError}
        />
      )}
    </>
  );
}

function ProviderDialog({
  provider,
  onClose,
  onSaved,
  onError,
}: {
  provider: LlmProviderInfo & { api_key?: string };
  onClose: () => void;
  onSaved: () => void;
  onError: (m: string) => void;
}) {
  const [p, setP] = useState(provider);
  const [key, setKey] = useState('');
  const [models, setModels] = useState<LlmModel[]>(provider.models || []);
  const [newModel, setNewModel] = useState('');
  const [remote, setRemote] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const isNew = !provider.id;

  const save = async () => {
    setBusy(true);
    try {
      await platformApi.upsertProvider({ ...p, models, api_key: key || undefined });
      onSaved();
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  const discover = async () => {
    try {
      setRemote(await platformApi.remoteModels(p.slug));
    } catch (e) {
      onError(errorMessage(e, 'Guarda primero el proveedor con su clave.'));
    }
  };

  const addModel = (id: string) => {
    const v = id.trim();
    if (v && !models.some((m) => m.id === v)) setModels([...models, { id: v, label: v }]);
    setNewModel('');
  };

  const setPrice = (i: number, field: 'input_per_1m' | 'output_per_1m', v: string) => {
    const n = v === '' ? null : parseFloat(v.replace(',', '.'));
    setModels(models.map((m, j) => (j === i ? { ...m, [field]: Number.isFinite(n as number) ? n : null } : m)));
  };

  return (
    <Dialog open onClose={() => !busy && onClose()} maxWidth="md" fullWidth>
      <DialogTitle>{isNew ? 'Nuevo proveedor de IA' : `Proveedor ${provider.name}`}</DialogTitle>
      <DialogContent sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2, pt: '12px !important' }}>
        <TextField size="small" label="Identificador" value={p.slug} disabled={!isNew} onChange={(e) => setP({ ...p, slug: e.target.value.toLowerCase() })} helperText="Prefijo de los modelos: identificador:modelo" />
        <TextField size="small" label="Nombre" value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} />
        <TextField select size="small" label="Tipo de API" value={p.kind} onChange={(e) => setP({ ...p, kind: e.target.value as 'openai' | 'azure' })}>
          <MenuItem value="openai">Compatible con OpenAI</MenuItem>
          <MenuItem value="azure">Azure OpenAI</MenuItem>
        </TextField>
        <TextField size="small" label="URL base" value={p.base_url || ''} onChange={(e) => setP({ ...p, base_url: e.target.value })} />
        {p.kind === 'azure' && (
          <TextField size="small" label="Versión de API" value={p.api_version || ''} onChange={(e) => setP({ ...p, api_version: e.target.value })} />
        )}
        <TextField
          size="small"
          type="password"
          label="Clave de API"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          helperText={provider.api_key ? `Actual: ${provider.api_key}. Vacío = no cambiar; «-» = borrar.` : 'Vacío si es un servidor local.'}
        />
        <Box sx={{ gridColumn: '1 / -1', display: 'flex', gap: 3 }}>
          <FormControlLabel control={<Switch checked={p.enabled} onChange={(e) => setP({ ...p, enabled: e.target.checked })} />} label="Activo" />
          <FormControlLabel control={<Switch checked={p.is_default} onChange={(e) => setP({ ...p, is_default: e.target.checked })} />} label="Predeterminado de la plataforma" />
        </Box>
        <Box sx={{ gridColumn: '1 / -1' }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Modelos ofrecidos (precio en USD por millón de tokens, para el coste interno)
          </Typography>
          {models.map((m, i) => (
            <Box key={m.id} sx={{ display: 'flex', gap: 1, alignItems: 'center', mb: 1 }}>
              <Typography sx={{ flex: 1, fontFamily: 'monospace', fontSize: 13 }}>{m.id}</Typography>
              <TextField size="small" label="Etiqueta" value={m.label || ''} onChange={(e) => setModels(models.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))} sx={{ width: 200 }} />
              <TextField size="small" label="Entrada" value={m.input_per_1m ?? ''} onChange={(e) => setPrice(i, 'input_per_1m', e.target.value)} sx={{ width: 90 }} />
              <TextField size="small" label="Salida" value={m.output_per_1m ?? ''} onChange={(e) => setPrice(i, 'output_per_1m', e.target.value)} sx={{ width: 90 }} />
              <IconButton size="small" onClick={() => setModels(models.filter((_, j) => j !== i))}>
                <DeleteOutlineIcon fontSize="small" />
              </IconButton>
            </Box>
          ))}
          <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
            <TextField size="small" label="Añadir modelo" value={newModel} onChange={(e) => setNewModel(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addModel(newModel)} />
            <Button size="small" onClick={() => addModel(newModel)} disabled={!newModel.trim()}>
              Añadir
            </Button>
            {!isNew && (
              <Button size="small" onClick={discover}>
                Consultar modelos del servidor
              </Button>
            )}
          </Box>
          {remote && (
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mt: 1 }}>
              {remote.length === 0 && <Typography variant="caption">El servidor no devolvió modelos.</Typography>}
              {remote.map((r) => (
                <Chip key={r} size="small" label={r} onClick={() => addModel(r)} variant={models.some((m) => m.id === r) ? 'filled' : 'outlined'} />
              ))}
            </Box>
          )}
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={save} disabled={busy || !p.slug || !p.name || !p.base_url}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}
