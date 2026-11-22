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
  LinearProgress,
  MenuItem,
  Paper,
  Switch,
  Tab,
  Tabs,
  TextField,
  Typography,
} from '@mui/material';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader, PageShell } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import { useWorkspace } from '../contexts/WorkspaceContext';
import {
  ContaPlusBatch,
  ContaPlusCompany,
  Integration,
  PlanInfo,
  RedesSummary,
  TENANT_STATUS_LABEL,
  TenantInfo,
  TenantLlm,
  formatEuros,
  formatTokens,
  platformApi,
} from '../services/platformApi';
import type { LlmSub, LlmSubIn } from '../services/platformApi';
import { errorMessage } from '../utils/errorMessage';
import { canEditPage } from '../utils/pagePermissions';

type Section = 'general' | 'ia' | 'integraciones' | 'suscripcion';
const SECTIONS: { id: Section; label: string }[] = [
  { id: 'general', label: 'Datos' },
  { id: 'ia', label: 'Modelo de IA' },
  { id: 'integraciones', label: 'Integraciones' },
  { id: 'suscripcion', label: 'Suscripción y uso' },
];

function Card({ title, children, actions }: { title: string; children: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: 3, mb: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 2, gap: 2 }}>
        <Typography variant="h6" sx={{ flex: 1, fontSize: 17 }}>
          {title}
        </Typography>
        {actions}
      </Box>
      {children}
    </Paper>
  );
}

function UsageBar({ label, value, max, format }: { label: string; value: number; max?: number | null; format?: (n: number) => string }) {
  const f = format ?? ((n: number) => n.toLocaleString('es-ES'));
  const pct = max ? Math.min(100, (value / max) * 100) : 0;
  return (
    <Box sx={{ mb: 2 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
        <Typography variant="body2">{label}</Typography>
        <Typography variant="body2" color="text.secondary">
          {f(value)} / {max ? f(max) : 'ilimitado'}
        </Typography>
      </Box>
      <LinearProgress variant="determinate" value={max ? pct : 0} color={pct >= 90 ? 'error' : pct >= 75 ? 'warning' : 'primary'} />
    </Box>
  );
}

export function EmpresaPage() {
  const { user, access } = useAuth();
  const canEdit = canEditPage('config', user, access);
  const [params, setParams] = useSearchParams();
  const section = (params.get('seccion') as Section) || 'general';
  const [info, setInfo] = useState<TenantInfo | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const reload = useCallback(async () => {
    try {
      setInfo(await platformApi.tenantInfo());
    } catch (e) {
      setError(errorMessage(e, 'No se pudo cargar la empresa.'));
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  useEffect(() => {
    const g = params.get('google');
    const pago = params.get('pago');
    if (g === 'ok') setNotice('Cuenta de Google conectada.');
    else if (g === 'error') setError(`No se pudo conectar Google. ${params.get('msg') || ''}`);
    else if (g === 'cancelado') setNotice('Conexión con Google cancelada.');
    if (pago === 'ok') setNotice('Pago completado. La suscripción se activará en unos segundos.');
    if (g || pago) {
      const next = new URLSearchParams(params);
      next.delete('google');
      next.delete('msg');
      next.delete('pago');
      setParams(next, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <PageShell maxWidth={1100}>
      <PageHeader
        eyebrow="Sistema"
        title={info?.nombre || 'Empresa'}
        subtitle={
          info ? (
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
              <Chip size="small" label={TENANT_STATUS_LABEL[info.estado] || info.estado} color={info.estado === 'active' ? 'success' : info.estado === 'trial' ? 'info' : 'warning'} />
              {info.plan && <Chip size="small" variant="outlined" label={`Plan ${info.plan.name}`} />}
              <Typography variant="body2" color="text.secondary">
                {info.url.replace(/\/app$/, '')}
              </Typography>
            </Box>
          ) : undefined
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')} sx={{ mb: 2 }}>
          {notice}
        </Alert>
      )}
      <Tabs
        value={section}
        onChange={(_, v) => setParams({ seccion: v })}
        sx={{ mb: 3, borderBottom: 1, borderColor: 'divider' }}
      >
        {SECTIONS.map((s) => (
          <Tab key={s.id} value={s.id} label={s.label} />
        ))}
      </Tabs>
      {!info ? (
        <CircularProgress />
      ) : section === 'general' ? (
        <>
          <GeneralSection info={info} canEdit={canEdit} onSaved={setInfo} onError={setError} />
          <BrandingCard canEdit={canEdit} onError={setError} onNotice={setNotice} />
        </>
      ) : section === 'ia' ? (
        <>
          <IaSection canEdit={canEdit} onError={setError} />
          <SuscripcionesIa canEdit={canEdit} onError={setError} onNotice={setNotice} />
        </>
      ) : section === 'integraciones' ? (
        <IntegracionesSection canEdit={canEdit} onError={setError} onNotice={setNotice} orgName={info.nombre} />
      ) : (
        <SuscripcionSection info={info} canEdit={canEdit} onError={setError} />
      )}
    </PageShell>
  );
}

// ─────────────────────────── Datos ───────────────────────────

function GeneralSection({
  info,
  canEdit,
  onSaved,
  onError,
}: {
  info: TenantInfo;
  canEdit: boolean;
  onSaved: (t: TenantInfo) => void;
  onError: (m: string) => void;
}) {
  const [nombre, setNombre] = useState(info.nombre);
  const [saving, setSaving] = useState(false);
  const [empresas, setEmpresas] = useState<{ slug: string; nombre: string; url: string; actual: boolean }[]>([]);

  useEffect(() => {
    platformApi.myTenants().then(setEmpresas).catch(() => setEmpresas([]));
  }, []);

  const save = async () => {
    setSaving(true);
    try {
      onSaved(await platformApi.updateTenant(nombre));
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Card title="Datos de la empresa">
        <Box sx={{ display: 'flex', gap: 2, alignItems: 'flex-start', flexWrap: 'wrap' }}>
          <TextField
            label="Nombre"
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            disabled={!canEdit}
            size="small"
            sx={{ minWidth: 320 }}
            helperText="Aparece en la consola y en las instrucciones de los agentes."
          />
          <TextField label="Dirección" value={info.url.replace(/\/app$/, '')} size="small" disabled sx={{ minWidth: 320 }} />
          {canEdit && (
            <Button variant="contained" onClick={save} disabled={saving || nombre.trim().length < 2 || nombre === info.nombre}>
              Guardar
            </Button>
          )}
        </Box>
      </Card>
      {empresas.length > 1 && (
        <Card title="Mis empresas">
          {empresas.map((e) => (
            <Box key={e.slug} sx={{ display: 'flex', alignItems: 'center', py: 1, gap: 2, borderBottom: 1, borderColor: 'divider' }}>
              <Typography sx={{ flex: 1 }}>{e.nombre}</Typography>
              {e.actual ? (
                <Chip size="small" label="Actual" />
              ) : (
                <Button size="small" href={e.url}>
                  Abrir
                </Button>
              )}
            </Box>
          ))}
        </Card>
      )}
    </>
  );
}

// ─────────────────────────── IA ───────────────────────────

function IaSection({ canEdit, onError }: { canEdit: boolean; onError: (m: string) => void }) {
  const [data, setData] = useState<TenantLlm | null>(null);
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);
  const [test, setTest] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    platformApi
      .tenantLlm()
      .then((d) => {
        setData(d);
        setValue(d.por_defecto || '');
      })
      .catch((e) => onError(errorMessage(e)));
  }, [onError]);

  const grouped = useMemo(() => {
    const g: Record<string, TenantLlm['modelos']> = {};
    (data?.modelos || []).forEach((m) => {
      (g[m.provider_name] ||= []).push(m);
    });
    return g;
  }, [data]);

  if (!data) return <CircularProgress />;

  const save = async () => {
    setBusy(true);
    try {
      const d = await platformApi.setTenantLlm(value || null);
      setData(d);
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const probar = async () => {
    setBusy(true);
    setTest(null);
    try {
      setTest(await platformApi.testTenantLlm(value || null));
    } catch (e) {
      setTest({ ok: false, error: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Modelo de IA por defecto">
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Los agentes usan este modelo salvo que tengan uno propio en su ficha. Solo aparecen los modelos incluidos en tu
        plan. Modelo en uso ahora: <b>{data.efectivo || '—'}</b>
      </Typography>
      <Box sx={{ display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap' }}>
        <TextField
          select
          size="small"
          label="Modelo"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          disabled={!canEdit}
          sx={{ minWidth: 380 }}
        >
          <MenuItem value="">
            <em>Automático (el predeterminado de la plataforma)</em>
          </MenuItem>
          {Object.entries(grouped).flatMap(([prov, models]) => [
            <MenuItem key={`h-${prov}`} disabled sx={{ fontSize: 12, opacity: 0.8 }}>
              {prov}
            </MenuItem>,
            ...models.map((m) => (
              <MenuItem key={m.ref} value={m.ref} sx={{ pl: 4 }}>
                {m.label}
                {m.input_per_1m != null && m.input_per_1m > 0 && (
                  <Typography component="span" variant="caption" color="text.secondary" sx={{ ml: 1 }}>
                    {m.input_per_1m} / {m.output_per_1m} $ por M tokens
                  </Typography>
                )}
              </MenuItem>
            )),
          ])}
        </TextField>
        {canEdit && (
          <Button variant="contained" onClick={save} disabled={busy || value === (data.por_defecto || '')}>
            Guardar
          </Button>
        )}
        {canEdit && (
          <Button variant="outlined" onClick={probar} disabled={busy}>
            Probar
          </Button>
        )}
        {busy && <CircularProgress size={20} />}
      </Box>
      {test && (
        <Alert severity={test.ok ? 'success' : 'error'} sx={{ mt: 2 }}>
          {test.ok
            ? `Responde correctamente${test.latency_ms ? ` en ${test.latency_ms} ms` : ''}${test.ref ? ` (${test.ref})` : ''}.`
            : String(test.error || 'Sin respuesta')}
        </Alert>
      )}
      {data.modelos.length === 0 && (
        <Alert severity="warning" sx={{ mt: 2 }}>
          No hay modelos disponibles. El operador de la plataforma debe dar de alta un proveedor de IA.
        </Alert>
      )}
    </Card>
  );
}

// ─────────────────────────── Integraciones ───────────────────────────

function IntegracionesSection({
  canEdit,
  onError,
  onNotice,
  orgName,
}: {
  canEdit: boolean;
  onError: (m: string) => void;
  onNotice: (m: string) => void;
  orgName: string;
}) {
  const [items, setItems] = useState<Integration[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState(false);

  const reload = useCallback(() => {
    platformApi.integrations().then(setItems).catch((e) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(reload, [reload]);

  const google = items?.find((i) => i.provider === 'google');

  const connect = async () => {
    setBusy(true);
    try {
      const { url } = await platformApi.googleConnect();
      window.location.href = url;
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };
  const disconnect = async () => {
    setBusy(true);
    try {
      await platformApi.googleDisconnect();
      reload();
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const prepare = async () => {
    setBusy(true);
    try {
      const r = await platformApi.googlePrepare(orgName, demo);
      onNotice(`Google Drive preparado: ${Object.keys(r.alias || {}).length} recursos listos para los agentes.`);
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (!items) return <CircularProgress />;

  return (
    <>
      <Card
        title="Google (Gmail, Sheets, Docs y Drive)"
        actions={
          google?.estado === 'conectado' ? (
            <Chip color="success" size="small" label={`Conectado${google.cuenta ? ` · ${google.cuenta}` : ''}`} />
          ) : google?.estado === 'error' ? (
            <Chip color="error" size="small" label="Hay que volver a conectar" />
          ) : (
            <Chip size="small" label="Sin conectar" />
          )
        }
      >
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Conecta la cuenta de Google del despacho. Los agentes leerán y prepararán correos, hojas y documentos en esa
          cuenta, siempre con las reglas de aprobación de cada conector. Cada empresa usa su propia cuenta.
        </Typography>
        {!google?.disponible && (
          <Alert severity="info" sx={{ mb: 2 }}>
            La plataforma todavía no tiene configurado el acceso a Google.
          </Alert>
        )}
        {canEdit && (
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'center' }}>
            <Button variant="contained" onClick={connect} disabled={busy || !google?.disponible}>
              {google?.estado === 'conectado' ? 'Reconectar' : 'Conectar Google'}
            </Button>
            {google?.estado === 'conectado' && (
              <>
                <Button variant="outlined" onClick={prepare} disabled={busy}>
                  Preparar Drive del despacho
                </Button>
                <FormControlLabel
                  control={<Switch size="small" checked={demo} onChange={(e) => setDemo(e.target.checked)} />}
                  label="con datos de demostración"
                />
                <Button color="error" onClick={disconnect} disabled={busy}>
                  Desconectar
                </Button>
              </>
            )}
            {busy && <CircularProgress size={20} />}
          </Box>
        )}
      </Card>
      <RedesSocialesCard canEdit={canEdit} onError={onError} onNotice={onNotice} />
      <OdooCard canEdit={canEdit} onError={onError} onNotice={onNotice} />
      <DevinCard canEdit={canEdit} onError={onError} onNotice={onNotice} />
      <EmailCard canEdit={canEdit} onError={onError} onNotice={onNotice} />
      <HiggsfieldCard canEdit={canEdit} onError={onError} onNotice={onNotice} />
      <ContaPlusCard canEdit={canEdit} onError={onError} />
    </>
  );
}

// ─────────────────────────── Redes sociales ───────────────────────────
//
// Una cuenta por departamento o una cuenta de empresa compartida. Los MCP las
// reciben por contexto (cwp_ctx.redes) según el departamento del agente.

const REDES_INFO: { id: string; nombre: string; ayuda: string }[] = [
  {
    id: 'instagram',
    nombre: 'Instagram',
    ayuda:
      'Token de la API de Instagram de una cuenta profesional (developers.facebook.com → app de Empresa → Instagram → «Generate access tokens»). Si es de corta duración, pega también el App secret para canjearlo por uno de 60 días.',
  },
  {
    id: 'tiktok',
    nombre: 'TikTok',
    ayuda:
      'Autorización OAuth de TikTok (Content Posting API). Se abre la página de TikTok, autorizas con la cuenta del departamento y pegas la URL a la que vuelve el navegador.',
  },
  {
    id: 'youtube',
    nombre: 'YouTube',
    ayuda:
      'Cuenta de Google del canal (YouTube, YouTube Analytics, GA4 y Search Console). Usa el mismo consentimiento web de Google que «Conectar Google», pero con los permisos de medios.',
  },
];

function RedesSocialesCard({
  canEdit,
  onError,
  onNotice,
}: {
  canEdit: boolean;
  onError: (m: string) => void;
  onNotice: (m: string) => void;
}) {
  const [data, setData] = useState<RedesSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [dlg, setDlg] = useState<string | null>(null);
  const [scope, setScope] = useState('');
  const [token, setToken] = useState('');
  const [secret, setSecret] = useState('');
  const [igId, setIgId] = useState('');
  const [retUrl, setRetUrl] = useState('');

  const reload = useCallback(() => {
    platformApi.redes().then(setData).catch((e) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(reload, [reload]);

  const depts = data?.departamentos ?? [];
  const scopeName = (s: string) =>
    s === 'empresa' ? 'empresa' : depts.find((d) => d.slug === s)?.nombre || s;

  const openDlg = (red: string) => {
    setDlg(red);
    setScope('');
    setToken('');
    setSecret('');
    setIgId('');
    setRetUrl('');
  };

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
      reload();
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const saveIg = () =>
    run(async () => {
      const r = await platformApi.saveInstagram({
        token,
        app_secret: secret || undefined,
        ig_user_id: igId.trim() || undefined,
        departamento: scope || null,
      });
      onNotice(`Instagram conectado${r.cuenta ? ` como @${r.cuenta}` : ''} · ámbito: ${r.ambito}.`);
      setDlg(null);
    });

  const startTiktok = () =>
    run(async () => {
      const r = await platformApi.tiktokIniciar(scope || null);
      window.open(r.url, '_blank', 'noopener');
    });

  const finishTiktok = () =>
    run(async () => {
      await platformApi.tiktokCompletar({ url: retUrl, departamento: scope || null });
      onNotice('TikTok conectado.');
      setDlg(null);
    });

  const connectYoutube = async () => {
    setBusy(true);
    try {
      const { url } = await platformApi.youtubeConectar(scope || null);
      window.location.href = url;
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  const remove = (red: string, slug: string) =>
    run(async () => {
      await platformApi.deleteRed(red, slug === 'empresa' ? null : slug);
      onNotice(`${scopeName(slug)} desconectado de ${red}.`);
    });

  if (!data) return <CircularProgress />;

  const dlgInfo = REDES_INFO.find((r) => r.id === dlg);

  return (
    <>
      <Card title="Redes sociales">
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Conecta las cuentas de Instagram, TikTok y YouTube. Cada departamento puede tener su propia cuenta; si solo
          conectas la de «empresa», esa cuenta sirve para todos los departamentos. Los agentes usan siempre la cuenta
          de su departamento cuando existe.
        </Typography>
        {REDES_INFO.map((r) => {
          const estados = data.redes[r.id] || {};
          const configurados = Object.entries(estados).filter(([, s]) => s.configurado);
          return (
            <Box
              key={r.id}
              sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 1.5, borderTop: '1px solid', borderColor: 'divider', flexWrap: 'wrap' }}
            >
              <Typography variant="body2" sx={{ minWidth: 90, fontWeight: 500 }}>
                {r.nombre}
              </Typography>
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', flex: 1 }}>
                {configurados.length === 0 && (
                  <Typography variant="body2" color="text.disabled">
                    Sin conectar
                  </Typography>
                )}
                {configurados.map(([slug, s]) => (
                  <Chip
                    key={slug}
                    size="small"
                    color={s.estado === 'error' ? 'error' : 'success'}
                    variant="outlined"
                    label={`${scopeName(slug)}${s.cuenta ? ` · ${s.cuenta}` : ''}`}
                    onDelete={canEdit ? () => remove(r.id, slug) : undefined}
                  />
                ))}
              </Box>
              {canEdit && (
                <Button size="small" variant="outlined" onClick={() => openDlg(r.id)} disabled={busy}>
                  Conectar
                </Button>
              )}
            </Box>
          );
        })}
      </Card>

      <Dialog open={dlg !== null} onClose={() => setDlg(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Conectar {dlgInfo?.nombre}</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2 }}>
          <Alert severity="info">{dlgInfo?.ayuda}</Alert>
          <TextField
            select
            size="small"
            label="Ámbito de la cuenta"
            value={scope}
            onChange={(e) => setScope(e.target.value)}
            helperText="«Empresa» comparte la cuenta con todos los departamentos sin cuenta propia."
          >
            <MenuItem value="">Empresa (compartida)</MenuItem>
            {depts.map((d) => (
              <MenuItem key={d.slug} value={d.slug}>
                {d.nombre}
              </MenuItem>
            ))}
          </TextField>

          {dlg === 'instagram' && (
            <>
              <TextField
                size="small"
                label="Token de acceso de Instagram"
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                fullWidth
              />
              <TextField
                size="small"
                label="App secret (opcional, para canjear un token de corta duración)"
                type="password"
                value={secret}
                onChange={(e) => setSecret(e.target.value)}
                fullWidth
              />
              <TextField
                size="small"
                label="Id de la cuenta de Instagram (solo con token de Facebook «EAA…», inicio de sesión unificado)"
                value={igId}
                onChange={(e) => setIgId(e.target.value)}
                fullWidth
              />
            </>
          )}

          {dlg === 'tiktok' && (
            <>
              <Button variant="outlined" onClick={startTiktok} disabled={busy}>
                1 · Abrir autorización de TikTok
              </Button>
              <TextField
                size="small"
                label="2 · Pega la URL de retorno (la del navegador tras autorizar)"
                value={retUrl}
                onChange={(e) => setRetUrl(e.target.value)}
                fullWidth
                placeholder="https://…?code=…&state=…"
              />
            </>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlg(null)}>Cancelar</Button>
          {dlg === 'instagram' && (
            <Button variant="contained" onClick={saveIg} disabled={busy || !token.trim()}>
              Guardar cuenta
            </Button>
          )}
          {dlg === 'tiktok' && (
            <Button variant="contained" onClick={finishTiktok} disabled={busy || !retUrl.trim()}>
              Completar conexión
            </Button>
          )}
          {dlg === 'youtube' && (
            <Button variant="contained" onClick={connectYoutube} disabled={busy}>
              Conectar con Google
            </Button>
          )}
          {busy && <CircularProgress size={20} />}
        </DialogActions>
      </Dialog>
    </>
  );
}

function ContaPlusCard({ canEdit, onError }: { canEdit: boolean; onError: (m: string) => void }) {
  const [companies, setCompanies] = useState<ContaPlusCompany[] | null>(null);
  const [batches, setBatches] = useState<ContaPlusBatch[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ codigo: '', nombre: '', comunidad: '' });
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);

  const reload = useCallback(() => {
    platformApi.contaplusCompanies().then(setCompanies).catch((e) => onError(errorMessage(e)));
    platformApi.contaplusBatches().then(setBatches).catch(() => setBatches([]));
  }, [onError]);
  useEffect(reload, [reload]);

  const upload = async () => {
    setBusy(true);
    try {
      await platformApi.contaplusUpload(form.codigo.trim(), form.nombre.trim(), form.comunidad.trim(), files);
      setOpen(false);
      setFiles([]);
      setForm({ codigo: '', nombre: '', comunidad: '' });
      reload();
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const download = async (b: ContaPlusBatch) => {
    try {
      const blob = await platformApi.contaplusDownload(b);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${b.empresa}-${b.lote}.zip`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  const markImported = async (b: ContaPlusBatch) => {
    try {
      await platformApi.contaplusMarkImported(b);
      reload();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  const remove = async (c: ContaPlusCompany) => {
    if (!window.confirm(`¿Quitar los ficheros de la empresa ${c.codigo}?`)) return;
    try {
      await platformApi.contaplusDelete(c.codigo);
      reload();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  const pendientes = batches.filter((b) => b.estado === 'pendientes');

  return (
    <Card
      title="ContaPlus"
      actions={
        canEdit ? (
          <Button size="small" variant="outlined" onClick={() => setOpen(true)}>
            Subir empresa
          </Button>
        ) : undefined
      }
    >
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Sube los ficheros de cada empresa de ContaPlus (una por comunidad): como mínimo SUBCTA.DBF y DIARIO.DBF, o un
        .zip con la carpeta. Los agentes consultan saldos y deudas y preparan lotes de asientos (SUENLACE.DAT) que
        descargas aquí para importarlos en ContaPlus. Vuelve a subir los DBF cuando quieras actualizar los datos.
      </Typography>
      {!companies ? (
        <CircularProgress size={20} />
      ) : companies.length === 0 ? (
        <Typography variant="body2">Aún no hay empresas de ContaPlus.</Typography>
      ) : (
        companies.map((c) => (
          <Box key={c.codigo} sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 1, borderBottom: 1, borderColor: 'divider' }}>
            <Typography sx={{ width: 90, fontFamily: 'monospace' }}>{c.codigo}</Typography>
            <Box sx={{ flex: 1 }}>
              <Typography variant="body2">
                {c.nombre}
                {c.comunidad ? ` · ${c.comunidad}` : ''}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {c.ficheros.join(', ') || 'sin ficheros'}
              </Typography>
            </Box>
            <Chip size="small" color={c.lista ? 'success' : 'warning'} label={c.lista ? 'Lista' : 'Falta SUBCTA.DBF'} />
            {canEdit && (
              <Button size="small" color="error" onClick={() => remove(c)}>
                Quitar
              </Button>
            )}
          </Box>
        ))
      )}
      <Typography variant="subtitle2" sx={{ mt: 3, mb: 1 }}>
        Lotes de asientos pendientes de importar ({pendientes.length})
      </Typography>
      {pendientes.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          No hay lotes pendientes.
        </Typography>
      ) : (
        pendientes.map((b) => (
          <Box key={`${b.empresa}/${b.lote}`} sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 1, borderBottom: 1, borderColor: 'divider' }}>
            <Box sx={{ flex: 1 }}>
              <Typography variant="body2">
                {b.empresa} · {b.lote}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {b.asientos ?? '?'} asientos ({b.primer_asiento}–{b.ultimo_asiento}) · total {b.total} €
                {b.origen ? ` · ${b.origen}` : ''}
              </Typography>
            </Box>
            <Button size="small" onClick={() => download(b)}>
              Descargar
            </Button>
            {canEdit && (
              <Button size="small" onClick={() => markImported(b)}>
                Marcar importado
              </Button>
            )}
          </Box>
        ))
      )}

      <Dialog open={open} onClose={() => !busy && setOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Subir empresa de ContaPlus</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          <TextField
            label="Código de empresa"
            size="small"
            value={form.codigo}
            onChange={(e) => setForm({ ...form, codigo: e.target.value })}
            helperText="El de ContaPlus (p. ej. EMP001 o 001)."
          />
          <TextField label="Nombre" size="small" value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} />
          <TextField
            label="Comunidad (ID en el registro)"
            size="small"
            value={form.comunidad}
            onChange={(e) => setForm({ ...form, comunidad: e.target.value })}
          />
          <Button variant="outlined" component="label">
            Elegir ficheros (.DBF, .CDX, .FPT o .zip)
            <input
              hidden
              type="file"
              multiple
              accept=".dbf,.DBF,.cdx,.CDX,.fpt,.FPT,.zip"
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
            />
          </Button>
          {files.length > 0 && (
            <Typography variant="caption" color="text.secondary">
              {files.map((f) => f.name).join(', ')}
            </Typography>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} disabled={busy}>
            Cancelar
          </Button>
          <Button variant="contained" onClick={upload} disabled={busy || !form.codigo.trim() || files.length === 0}>
            {busy ? 'Subiendo…' : 'Subir'}
          </Button>
        </DialogActions>
      </Dialog>
    </Card>
  );
}

// ─────────────────────────── Suscripción ───────────────────────────

function SuscripcionSection({ info, canEdit, onError }: { info: TenantInfo; canEdit: boolean; onError: (m: string) => void }) {
  const [plans, setPlans] = useState<PlanInfo[]>([]);
  const [busy, setBusy] = useState('');

  useEffect(() => {
    platformApi.billingPlans().then(setPlans).catch(() => setPlans([]));
  }, []);

  const go = async (fn: () => Promise<{ url: string }>, key: string) => {
    setBusy(key);
    try {
      const { url } = await fn();
      window.location.href = url;
    } catch (e) {
      onError(errorMessage(e));
      setBusy('');
    }
  };

  const u = info.uso || {};
  const trialDays = info.prueba_hasta ? Math.ceil((new Date(info.prueba_hasta).getTime() - Date.now()) / 86400000) : null;

  return (
    <>
      <Card
        title="Suscripción"
        actions={
          canEdit && info.suscripcion.cliente && info.cobros_disponibles ? (
            <Button size="small" variant="outlined" onClick={() => go(platformApi.portal, 'portal')} disabled={!!busy}>
              Facturas y método de pago
            </Button>
          ) : undefined
        }
      >
        <Typography variant="body2" sx={{ mb: 1 }}>
          Plan actual: <b>{info.plan?.name || 'Sin plan'}</b>
          {info.plan ? ` · ${formatEuros(info.plan.price_month_cents, info.plan.currency)}/mes` : ''}
        </Typography>
        {info.estado === 'trial' && trialDays != null && (
          <Alert severity={trialDays <= 3 ? 'warning' : 'info'} sx={{ mb: 1 }}>
            Periodo de prueba: {trialDays > 0 ? `quedan ${trialDays} días` : 'ha terminado'}. Elige un plan para seguir
            usando la plataforma sin interrupciones.
          </Alert>
        )}
        {info.estado === 'past_due' && (
          <Alert severity="warning" sx={{ mb: 1 }}>
            El último cobro no se pudo completar. Actualiza el método de pago.
          </Alert>
        )}
        {info.suscripcion.fin_periodo && (
          <Typography variant="body2" color="text.secondary">
            Próxima renovación: {new Date(info.suscripcion.fin_periodo).toLocaleDateString('es-ES')}
          </Typography>
        )}
        {!info.cobros_disponibles && (
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
            Los pagos online no están activados en esta plataforma; contacta con el proveedor para cambiar de plan.
          </Typography>
        )}
      </Card>

      <Card title={`Uso de ${u.mes || 'este mes'}`}>
        <UsageBar label="Usuarios" value={u.usuarios || 0} max={u.max_usuarios} />
        <UsageBar label="Agentes" value={u.agentes || 0} max={u.max_agentes} />
        <UsageBar label="Tokens de IA" value={u.tokens_mes || 0} max={u.max_tokens_mes} format={(n) => formatTokens(n)} />
      </Card>

      {plans.length > 0 && (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 2 }}>
          {plans.map((p) => {
            const current = info.plan?.code === p.code;
            return (
              <Paper key={p.code} variant="outlined" sx={{ p: 3, borderColor: current ? 'primary.main' : undefined }}>
                <Typography variant="h6">{p.name}</Typography>
                <Typography variant="h5" sx={{ my: 1 }}>
                  {formatEuros(p.price_month_cents, p.currency)}
                  <Typography component="span" variant="body2" color="text.secondary">
                    /mes
                  </Typography>
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ minHeight: 40 }}>
                  {p.description}
                </Typography>
                <Typography variant="body2" sx={{ mt: 1 }}>
                  {p.max_users ?? '∞'} usuarios · {p.max_agents ?? '∞'} agentes · {formatTokens(p.monthly_tokens)} tokens/mes
                </Typography>
                {canEdit && info.cobros_disponibles && (
                  <Button
                    fullWidth
                    sx={{ mt: 2 }}
                    variant={current ? 'outlined' : 'contained'}
                    disabled={!!busy || (current && info.estado === 'active')}
                    onClick={() => go(() => platformApi.checkout(p.code), p.code)}
                  >
                    {current ? (info.estado === 'active' ? 'Plan actual' : 'Activar este plan') : 'Cambiar a este plan'}
                  </Button>
                )}
              </Paper>
            );
          })}
        </Box>
      )}
    </>
  );
}

function SuscripcionesIa({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [subs, setSubs] = useState<LlmSub[]>([]);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ proveedor: 'openai', nombre: '', api_key: '', base_url: '', modelos: '', prioridad: '0' });
  const load = useCallback(() => {
    platformApi.llmSubs().then(setSubs).catch((e: unknown) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => { load(); }, [load]);

  const crear = async () => {
    setBusy(true);
    try {
      const p: LlmSubIn = {
        proveedor: form.proveedor, nombre: form.nombre, api_key: form.api_key || undefined,
        base_url: form.base_url || undefined,
        modelos: form.modelos.split(',').map((s) => s.trim()).filter(Boolean),
        prioridad: parseInt(form.prioridad, 10) || 0,
      };
      await platformApi.createLlmSub(p);
      setOpen(false);
      setForm({ proveedor: 'openai', nombre: '', api_key: '', base_url: '', modelos: '', prioridad: '0' });
      onNotice('Suscripción guardada');
      load();
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const probar = async (id: string) => {
    const r = await platformApi.testLlmSub(id).catch((e: unknown) => ({ ok: false, error: errorMessage(e) })) as Record<string, unknown>;
    onNotice(r.ok ? `OK · ${r.model || ''} · ${r.latencia_ms ?? '?'}ms` : `Fallo: ${r.error || 'sin respuesta'}`);
  };
  const borrar = async (id: string) => {
    if (!window.confirm('¿Eliminar la suscripción?')) return;
    await platformApi.deleteLlmSub(id).catch((e: unknown) => onError(errorMessage(e)));
    load();
  };

  return (
    <Box sx={{ mt: 3 }}>
      <Card title="Suscripciones de IA"
        actions={canEdit ? <Button variant="outlined" size="small" onClick={() => setOpen((o) => !o)}>Añadir</Button> : undefined}>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Las suscripciones de IA contratadas por la empresa, con su API key. El router elige el modelo más eficiente
          por tarea entre ellas y las de la plataforma.
        </Typography>
        {subs.length === 0 && (
          <Typography variant="body2" color="text.secondary">Sin suscripciones propias — se usan las de la plataforma.</Typography>
        )}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {subs.map((s) => (
            <Box key={s.id} sx={{ display: 'flex', alignItems: 'center', gap: 2, p: 1, border: '1px solid', borderColor: 'divider', borderRadius: 1 }}>
              <Box sx={{ flex: 1 }}>
                <b>{s.nombre}</b>{' '}
                <Typography component="span" variant="caption" color="text.secondary">
                  {s.proveedor} · {s.modelos.join(', ') || 'modelos por defecto'}
                </Typography>
              </Box>
              <Typography variant="caption" color="text.secondary">{s.tiene_clave ? 'clave propia' : 'clave plataforma'}</Typography>
              {canEdit && <Button size="small" onClick={() => void probar(s.id)}>Probar</Button>}
              {canEdit && <Button size="small" color="error" onClick={() => void borrar(s.id)}>Borrar</Button>}
            </Box>
          ))}
        </Box>
        {open && (
          <Box sx={{ mt: 2, p: 2, border: '1px dashed', borderColor: 'divider', borderRadius: 1, display: 'flex', flexDirection: 'column', gap: 2 }}>
            <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
              <TextField select label="Proveedor" size="small" value={form.proveedor}
                onChange={(e) => setForm({ ...form, proveedor: e.target.value })} sx={{ minWidth: 150 }}>
                {['openai', 'gemini', 'anthropic', 'mistral', 'deepseek', 'qwen', 'local', 'custom'].map((p) => (
                  <MenuItem key={p} value={p}>{p}</MenuItem>
                ))}
              </TextField>
              <TextField label="Nombre" size="small" value={form.nombre}
                onChange={(e) => setForm({ ...form, nombre: e.target.value })} required />
              <TextField label="API key" size="small" type="password" value={form.api_key}
                onChange={(e) => setForm({ ...form, api_key: e.target.value })} sx={{ minWidth: 220 }} />
              <TextField label="URL base (opcional)" size="small" value={form.base_url}
                onChange={(e) => setForm({ ...form, base_url: e.target.value })} sx={{ minWidth: 240 }}
                placeholder="https://…/v1" />
              <TextField label="Modelos (coma)" size="small" value={form.modelos}
                onChange={(e) => setForm({ ...form, modelos: e.target.value })} sx={{ minWidth: 220 }} />
              <TextField label="Prioridad" size="small" value={form.prioridad}
                onChange={(e) => setForm({ ...form, prioridad: e.target.value })} sx={{ width: 110 }} />
            </Box>
            <Box sx={{ display: 'flex', gap: 1 }}>
              <Button variant="contained" size="small" disabled={busy || !form.nombre.trim()} onClick={() => void crear()}>Guardar</Button>
              <Button size="small" onClick={() => setOpen(false)}>Cancelar</Button>
            </Box>
          </Box>
        )}
      </Card>
    </Box>
  );
}

function BrandingCard({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const { reload } = useWorkspace();
  const [logo, setLogo] = useState<string | null>(null);
  const [color, setColor] = useState<string>('#0f766e');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    platformApi.tenantBranding().then((b) => { setLogo(b.logo); if (b.color) setColor(b.color); }).catch(() => undefined);
  }, []);
  const onFile = (f: File | undefined) => {
    if (!f) return;
    const r = new FileReader();
    r.onload = () => setLogo(String(r.result || ''));
    r.readAsDataURL(f);
  };
  const save = async () => {
    setBusy(true);
    try {
      await platformApi.setTenantBranding({ logo: logo || null, color: color || null });
      await reload();
      onNotice('Marca guardada');
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Box sx={{ mt: 3 }}>
      <Card title="Marca de la empresa">
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Logo y color de resalto de la empresa en la plataforma.
        </Typography>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 3, flexWrap: 'wrap' }}>
          {logo
            ? <Box component="img" src={logo} alt="logo" sx={{ height: 40, maxWidth: 160, objectFit: 'contain' }} />
            : <Typography variant="caption" color="text.secondary">Sin logo</Typography>}
          {canEdit && (
            <Button component="label" variant="outlined" size="small">
              Subir logo
              <input hidden type="file" accept="image/*" onChange={(e) => onFile(e.target.files?.[0])} />
            </Button>
          )}
          {canEdit && (
            <input type="color" value={color} onChange={(e) => setColor(e.target.value)}
              style={{ width: 44, height: 32, border: 'none', background: 'none', cursor: 'pointer' }} />
          )}
          {canEdit && (
            <Button variant="contained" size="small" disabled={busy} onClick={() => void save()}>Guardar marca</Button>
          )}
        </Box>
      </Card>
    </Box>
  );
}


function OdooCard({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [cfg, setCfg] = useState<{ configurado: boolean; url: string | null; db: string | null; usuario: string | null; company_id: number | null; estado: string } | null>(null);
  const [form, setForm] = useState({ url: '', db: '', usuario: '', api_key: '', company_id: '' });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const load = useCallback(() => {
    platformApi.odooIntegration().then((c) => {
      setCfg(c);
      if (c.url) setForm((f) => ({ ...f, url: c.url || '', db: c.db || '', usuario: c.usuario || '',
        company_id: c.company_id ? String(c.company_id) : '' }));
    }).catch((e: unknown) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => { load(); }, [load]);

  const guardar = async () => {
    setBusy(true);
    try {
      await platformApi.setOdooIntegration({ url: form.url, db: form.db, usuario: form.usuario,
        api_key: form.api_key, company_id: form.company_id ? parseInt(form.company_id, 10) : null });
      setOpen(false); load();
      onNotice('Odoo configurado — una empresa CWP = una empresa Odoo');
    } catch (e) { onError(errorMessage(e)); } finally { setBusy(false); }
  };
  const probar = async () => {
    setBusy(true);
    const r = await platformApi.testOdooIntegration({ url: form.url, db: form.db, usuario: form.usuario,
      api_key: form.api_key }).catch((e: unknown) => ({ ok: false, error: errorMessage(e) }));
    onNotice(r.ok ? `Conexión OK · Odoo ${r.version || ''}` : `Fallo: ${r.error || 'sin respuesta'}`);
    setBusy(false);
  };
  const borrar = async () => {
    if (!window.confirm('¿Quitar la configuración de Odoo?')) return;
    setBusy(true);
    try { await platformApi.deleteOdooIntegration(); load(); } catch (e) { onError(errorMessage(e)); }
    setBusy(false);
  };

  return (
    <Card title="Odoo (ERP · CRM · Facturación · Compras · Marketing)"
      actions={<Chip size="small" label={cfg?.configurado ? `Conectado · ${cfg.db || ''}` : 'Sin configurar'}
                     color={cfg?.configurado ? 'success' : 'default'} />}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Una empresa de CWP = una empresa de Odoo. Los agentes crean ofertas, pedidos, facturas, clientes y
        oportunidades en tu instancia con las reglas de aprobación del conector.
      </Typography>
      {cfg?.configurado && (
        <Typography variant="body2" sx={{ mb: 2 }}>
          <b>{cfg.url}</b> · BD <b>{cfg.db}</b> · usuario <b>{cfg.usuario}</b>
          {cfg.company_id ? ` · empresa ${cfg.company_id}` : ''}
        </Typography>
      )}
      {canEdit && (
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', alignItems: 'center' }}>
          <Button variant="contained" size="small" onClick={() => setOpen((o) => !o)}>
            {cfg?.configurado ? 'Editar' : 'Configurar'}
          </Button>
          {cfg?.configurado && <Button color="error" size="small" onClick={() => void borrar()} disabled={busy}>Quitar</Button>}
        </Box>
      )}
      {open && canEdit && (
        <Box sx={{ mt: 2, p: 2, border: '1px dashed', borderColor: 'divider', borderRadius: 1,
                   display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField label="URL" size="small" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })}
              placeholder="https://odoo.midominio.com" sx={{ minWidth: 240 }} />
            <TextField label="Base de datos" size="small" value={form.db} onChange={(e) => setForm({ ...form, db: e.target.value })} />
            <TextField label="Usuario" size="small" value={form.usuario} onChange={(e) => setForm({ ...form, usuario: e.target.value })} />
            <TextField label="API key" size="small" type="password" value={form.api_key}
              onChange={(e) => setForm({ ...form, api_key: e.target.value })} sx={{ minWidth: 220 }} />
            <TextField label="Empresa ID (opcional)" size="small" value={form.company_id}
              onChange={(e) => setForm({ ...form, company_id: e.target.value })} sx={{ width: 170 }} />
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button variant="contained" size="small" disabled={busy || !form.url || !form.db || !form.usuario || !form.api_key}
              onClick={() => void guardar()}>Guardar</Button>
            <Button variant="outlined" size="small" disabled={busy} onClick={() => void probar()}>Probar</Button>
            <Button size="small" onClick={() => setOpen(false)}>Cancelar</Button>
          </Box>
        </Box>
      )}
    </Card>
  );
}


function DevinCard({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [cfg, setCfg] = useState<{ configurado: boolean; api_url: string | null; org_id: string | null; modelo: string | null; estado: string } | null>(null);
  const [form, setForm] = useState({ api_key: '', org_id: '', api_url: 'https://api.devin.ai', modelo: 'swe' });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const load = useCallback(() => {
    platformApi.devinIntegration().then((c) => {
      setCfg(c);
      if (c.api_url) setForm((f) => ({ ...f, api_url: c.api_url || f.api_url, org_id: c.org_id || '', modelo: c.modelo || 'swe' }));
    }).catch((e: unknown) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => { load(); }, [load]);

  const guardar = async () => {
    setBusy(true);
    try {
      await platformApi.setDevinIntegration({ api_key: form.api_key, org_id: form.org_id || null,
        api_url: form.api_url, modelo: form.modelo });
      setOpen(false); load();
      onNotice('Devin configurado — los agentes ya pueden crear sesiones SWE');
    } catch (e) { onError(errorMessage(e)); } finally { setBusy(false); }
  };
  const probar = async () => {
    setBusy(true);
    const r = await platformApi.testDevinIntegration({ api_key: form.api_key, org_id: form.org_id || null,
      api_url: form.api_url }).catch((e: unknown) => ({ ok: false, error: errorMessage(e) }));
    onNotice(r.ok ? `Conexión OK · Devin API ${r.status || ''}` : `Fallo: ${r.error || 'sin respuesta'}`);
    setBusy(false);
  };
  const borrar = async () => {
    if (!window.confirm('¿Quitar la configuración de Devin?')) return;
    setBusy(true);
    try { await platformApi.deleteDevinIntegration(); load(); } catch (e) { onError(errorMessage(e)); }
    setBusy(false);
  };

  return (
    <Card title="Devin (agente SWE en la nube)"
      actions={<Chip size="small" label={cfg?.configurado ? `Conectado${cfg.org_id ? ` · org ${cfg.org_id}` : ''}` : 'Sin configurar'}
                     color={cfg?.configurado ? 'success' : 'default'} />}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Tus digital workers delegan trabajos de código e investigación a sesiones de Devin que corren SWE-2:
        crear sesión, mandar mensajes, leer estado y resultado. Clave de Service User de api.devin.ai.
      </Typography>
      {cfg?.configurado && (
        <Typography variant="body2" sx={{ mb: 2 }}>
          <b>{cfg.api_url}</b> · modelo <b>{cfg.modelo || 'swe'}</b>{cfg.org_id ? ` · org ${cfg.org_id}` : ' · cuenta personal'}
        </Typography>
      )}
      {canEdit && (
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', alignItems: 'center' }}>
          <Button variant="contained" size="small" onClick={() => setOpen((o) => !o)}>
            {cfg?.configurado ? 'Editar' : 'Configurar'}
          </Button>
          {cfg?.configurado && <Button color="error" size="small" onClick={() => void borrar()} disabled={busy}>Quitar</Button>}
        </Box>
      )}
      {open && canEdit && (
        <Box sx={{ mt: 2, p: 2, border: '1px dashed', borderColor: 'divider', borderRadius: 1,
                   display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField label="API key (apk_/cog_)" size="small" type="password" value={form.api_key}
              onChange={(e) => setForm({ ...form, api_key: e.target.value })} sx={{ minWidth: 280 }} />
            <TextField label="Org ID (opcional)" size="small" value={form.org_id}
              onChange={(e) => setForm({ ...form, org_id: e.target.value })} sx={{ width: 220 }} />
            <TextField label="API URL" size="small" value={form.api_url}
              onChange={(e) => setForm({ ...form, api_url: e.target.value })} sx={{ minWidth: 240 }} />
            <TextField label="Modelo" size="small" value={form.modelo}
              onChange={(e) => setForm({ ...form, modelo: e.target.value })} sx={{ width: 130 }} />
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button variant="contained" size="small" disabled={busy || !form.api_key} onClick={() => void guardar()}>Guardar</Button>
            <Button variant="outlined" size="small" disabled={busy || !form.api_key} onClick={() => void probar()}>Probar</Button>
            <Button size="small" onClick={() => setOpen(false)}>Cancelar</Button>
          </Box>
        </Box>
      )}
    </Card>
  );
}


function EmailCard({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [cfg, setCfg] = useState<Record<string, unknown> & { configurado: boolean; estado: string } | null>(null);
  const [form, setForm] = useState({ imap_host: '', smtp_host: '', usuario: '', password: '',
    imap_port: '993', smtp_port: '587', remitente: '', nombre_remitente: '', carpeta: 'INBOX' });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const load = useCallback(() => {
    platformApi.emailIntegration().then((c) => {
      setCfg(c);
      setForm((f) => ({ ...f, imap_host: String(c.imap_host || ''), smtp_host: String(c.smtp_host || ''),
        usuario: String(c.usuario || ''), imap_port: String(c.imap_port || 993),
        smtp_port: String(c.smtp_port || 587), remitente: String(c.remitente || ''),
        nombre_remitente: String(c.nombre_remitente || ''), carpeta: String(c.carpeta || 'INBOX') }));
    }).catch((e: unknown) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => { load(); }, [load]);

  const guardar = async () => {
    setBusy(true);
    try {
      await platformApi.setEmailIntegration({ imap_host: form.imap_host, smtp_host: form.smtp_host,
        usuario: form.usuario, password: form.password,
        imap_port: parseInt(form.imap_port, 10), smtp_port: parseInt(form.smtp_port, 10),
        remitente: form.remitente || undefined, nombre_remitente: form.nombre_remitente || undefined,
        carpeta: form.carpeta });
      setOpen(false); load();
      onNotice('Buzón configurado — los agentes ya pueden leer y enviar correo');
    } catch (e) { onError(errorMessage(e)); } finally { setBusy(false); }
  };
  const probar = async () => {
    setBusy(true);
    const r = await platformApi.testEmailIntegration({ imap_host: form.imap_host, smtp_host: form.smtp_host,
      usuario: form.usuario, password: form.password,
      imap_port: parseInt(form.imap_port, 10), smtp_port: parseInt(form.smtp_port, 10) })
      .catch((e: unknown) => ({ ok: false, imap: errorMessage(e), smtp: '' }));
    onNotice(r.ok ? 'Conexión OK · IMAP y SMTP responden'
      : `Fallo — IMAP: ${r.imap || '?'} · SMTP: ${r.smtp || '?'}`);
    setBusy(false);
  };
  const borrar = async () => {
    if (!window.confirm('¿Quitar la configuración del buzón?')) return;
    setBusy(true);
    try { await platformApi.deleteEmailIntegration(); load(); } catch (e) { onError(errorMessage(e)); }
    setBusy(false);
  };

  return (
    <Card title="Email (buzón corporativo · IMAP/SMTP)"
      actions={<Chip size="small" label={cfg?.configurado ? `Conectado · ${String(cfg.usuario || '')}` : 'Sin configurar'}
                     color={cfg?.configurado ? 'success' : 'default'} />}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Un buzón por empresa: los agentes leen la bandeja, buscan correos y envían respuestas con
        las reglas de aprobación del conector. Compatible con cualquier IMAP/SMTP.
      </Typography>
      {canEdit && (
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>
          <Button variant="contained" size="small" onClick={() => setOpen((o) => !o)}>
            {cfg?.configurado ? 'Editar' : 'Configurar'}
          </Button>
          {cfg?.configurado && <Button color="error" size="small" onClick={() => void borrar()} disabled={busy}>Quitar</Button>}
        </Box>
      )}
      {open && canEdit && (
        <Box sx={{ mt: 2, p: 2, border: '1px dashed', borderColor: 'divider', borderRadius: 1,
                   display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField label="IMAP host" size="small" value={form.imap_host} onChange={(e) => setForm({ ...form, imap_host: e.target.value })} placeholder="imap.midominio.com" />
            <TextField label="Puerto IMAP" size="small" value={form.imap_port} onChange={(e) => setForm({ ...form, imap_port: e.target.value })} sx={{ width: 110 }} />
            <TextField label="SMTP host" size="small" value={form.smtp_host} onChange={(e) => setForm({ ...form, smtp_host: e.target.value })} placeholder="smtp.midominio.com" />
            <TextField label="Puerto SMTP" size="small" value={form.smtp_port} onChange={(e) => setForm({ ...form, smtp_port: e.target.value })} sx={{ width: 110 }} />
            <TextField label="Usuario" size="small" value={form.usuario} onChange={(e) => setForm({ ...form, usuario: e.target.value })} />
            <TextField label="Contraseña" size="small" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            <TextField label="Remitente" size="small" value={form.remitente} onChange={(e) => setForm({ ...form, remitente: e.target.value })} placeholder="= usuario si vacío" />
            <TextField label="Nombre remitente" size="small" value={form.nombre_remitente} onChange={(e) => setForm({ ...form, nombre_remitente: e.target.value })} />
            <TextField label="Carpeta" size="small" value={form.carpeta} onChange={(e) => setForm({ ...form, carpeta: e.target.value })} sx={{ width: 120 }} />
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button variant="contained" size="small" disabled={busy || !form.imap_host || !form.smtp_host || !form.usuario || !form.password} onClick={() => void guardar()}>Guardar</Button>
            <Button variant="outlined" size="small" disabled={busy} onClick={() => void probar()}>Probar</Button>
            <Button size="small" onClick={() => setOpen(false)}>Cancelar</Button>
          </Box>
        </Box>
      )}
    </Card>
  );
}


function HiggsfieldCard({ canEdit, onError, onNotice }: { canEdit: boolean; onError: (m: string) => void; onNotice: (m: string) => void }) {
  const [cfg, setCfg] = useState<Record<string, unknown> & { configurado: boolean; estado: string } | null>(null);
  const [form, setForm] = useState({ api_key_id: '', api_key_secret: '', base_url: 'https://api.higgsfield.ai' });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const load = useCallback(() => {
    platformApi.higgsfieldIntegration().then((c) => {
      setCfg(c);
      setForm((f) => ({ ...f, api_key_id: String(c.api_key_id || ''),
        base_url: String(c.base_url || 'https://api.higgsfield.ai') }));
    }).catch((e: unknown) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(() => { load(); }, [load]);
  const guardar = async () => {
    setBusy(true);
    try {
      await platformApi.setHiggsfieldIntegration({ api_key_id: form.api_key_id,
        api_key_secret: form.api_key_secret, base_url: form.base_url });
      onNotice('Credenciales Higgsfield guardadas');
      load();
      setOpen(false);
    } catch (e) { onError(errorMessage(e)); }
    setBusy(false);
  };
  const probar = async () => {
    setBusy(true);
    const r = await platformApi.testHiggsfieldIntegration({ api_key_id: form.api_key_id,
      api_key_secret: form.api_key_secret, base_url: form.base_url })
      .catch((e: unknown) => ({ ok: false, auth: errorMessage(e) }));
    onNotice(r && (r as Record<string, unknown>).ok
      ? 'Credenciales válidas'
      : `Fallo — ${String((r as Record<string, unknown>)?.auth || '?')}`);
    setBusy(false);
  };
  const borrar = async () => {
    if (!window.confirm('¿Quitar la configuración de Higgsfield?')) return;
    setBusy(true);
    try { await platformApi.deleteHiggsfieldIntegration(); load(); } catch (e) { onError(errorMessage(e)); }
    setBusy(false);
  };

  return (
    <Card title="Higgsfield (vídeo/imagen con IA)"
      actions={<Chip size="small" label={cfg?.configurado ? `Conectado · ${String(cfg.api_key_id || '')}` : 'Sin configurar'}
                     color={cfg?.configurado ? 'success' : 'default'} />}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Cuenta API de Higgsfield por empresa: los agentes generan vídeo e imagen con
        las tools `hf_*` (hf_modelos, hf_generar, hf_estado_peticion, hf_cancelar).
        Credenciales «Key ID» y «Key Secret» desde Higgsfield Console.
      </Typography>
      {canEdit && (
        <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>
          <Button variant="contained" size="small" onClick={() => setOpen((o) => !o)}>
            {cfg?.configurado ? 'Editar' : 'Configurar'}
          </Button>
          {cfg?.configurado && <Button color="error" size="small" onClick={() => void borrar()} disabled={busy}>Quitar</Button>}
        </Box>
      )}
      {open && canEdit && (
        <Box sx={{ mt: 2, p: 2, border: '1px dashed', borderColor: 'divider', borderRadius: 1,
                   display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField label="Key ID" size="small" value={form.api_key_id} onChange={(e) => setForm({ ...form, api_key_id: e.target.value })} />
            <TextField label="Key Secret" size="small" type="password" value={form.api_key_secret} onChange={(e) => setForm({ ...form, api_key_secret: e.target.value })} />
            <TextField label="Base URL" size="small" value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} sx={{ minWidth: 260 }} />
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button variant="contained" size="small" disabled={busy || !form.api_key_id || !form.api_key_secret} onClick={() => void guardar()}>Guardar</Button>
            <Button variant="outlined" size="small" disabled={busy || !form.api_key_id || !form.api_key_secret} onClick={() => void probar()}>Probar</Button>
            <Button size="small" onClick={() => setOpen(false)}>Cancelar</Button>
          </Box>
        </Box>
      )}
    </Card>
  );
}
