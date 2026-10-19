/**
 * CWP 5.0 · Paquetes .cwpkg (superadmin): subir una empresa virtual en un solo archivo
 * (agentes, skills, conocimiento y MCP), revisar la vista previa, instalar o actualizar y revertir.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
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
import UploadFileIcon from '@mui/icons-material/UploadFile';
import VerifiedIcon from '@mui/icons-material/Verified';
import UndoIcon from '@mui/icons-material/Undo';
import { AdminTenant, platformApi } from '../../services/platformApi';
import {
  ACTION_LABEL,
  InstallOptions,
  McpCatalogItem,
  PackageAction,
  PackageInstall,
  PackagePreview,
  PackageRelease,
  workspaceApi,
} from '../../services/workspaceApi';
import { errorMessage } from '../../utils/errorMessage';
import { DepartmentChip } from '../workspace/Workspace';

const ACTION_COLOR: Record<PackageAction, 'success' | 'info' | 'warning' | 'default' | 'error'> = {
  nuevo: 'success',
  actualizar: 'info',
  conflicto: 'warning',
  personalizado: 'default',
  existente: 'default',
  sin_cambios: 'default',
  retirado: 'default',
};

function kb(n: number): string {
  return n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}

export function PackagesSection({ onError }: { onError: (m: string) => void }) {
  const [rows, setRows] = useState<PackageRelease[] | null>(null);
  const [installs, setInstalls] = useState<PackageInstall[]>([]);
  const [catalog, setCatalog] = useState<McpCatalogItem[]>([]);
  const [tenants, setTenants] = useState<AdminTenant[]>([]);
  const [selected, setSelected] = useState<PackageRelease | null>(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState<{ text: string; warnings?: string[] } | null>(null);
  const [view, setView] = useState<'paquetes' | 'instalaciones' | 'mcp'>('paquetes');
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    workspaceApi.packages().then(setRows).catch((e) => onError(errorMessage(e)));
    workspaceApi.installs().then(setInstalls).catch(() => undefined);
    workspaceApi.mcpCatalog().then(setCatalog).catch(() => undefined);
    platformApi.tenants().then(setTenants).catch(() => undefined);
  }, [onError]);
  useEffect(load, [load]);

  const upload = async (f: File | undefined) => {
    if (!f) return;
    setUploading(true);
    try {
      const res = await workspaceApi.uploadPackage(f);
      setNotice({
        text: res.nuevo
          ? `Subido ${res.paquete.nombre} ${res.paquete.version}. Revisa la vista previa antes de instalarlo.`
          : `${res.paquete.nombre} ${res.paquete.version} ya estaba en el catálogo (mismo contenido).`,
        warnings: res.avisos,
      });
      load();
      setSelected(res.paquete);
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const rollback = async (i: PackageInstall) => {
    if (!window.confirm(`¿Revertir ${i.paquete} ${i.version} en ${i.empresa}? Se borra lo que creó y se restaura lo que modificó.`)) return;
    try {
      const r = await workspaceApi.rollbackInstall(i.id);
      setNotice({ text: `Revertido: ${JSON.stringify(r.resultado)}` });
      load();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  return (
    <>
      <Paper variant="outlined" sx={{ p: 3, mb: 3, display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap' }}>
        <Box sx={{ flex: 1, minWidth: 260 }}>
          <Typography variant="h6">Cargar empresa o paquete (.cwpkg)</Typography>
          <Typography variant="body2" color="text.secondary">
            Un solo archivo con la empresa virtual: departamentos, agentes, skills, conocimiento (general y por
            departamento), conectores MCP, logo y colores. También sirve para vender o actualizar paquetes.
          </Typography>
        </Box>
        <input ref={fileRef} type="file" accept=".cwpkg,.zip,application/zip" hidden onChange={(e) => void upload(e.target.files?.[0])} />
        <Button variant="contained" startIcon={uploading ? <CircularProgress size={16} color="inherit" /> : <UploadFileIcon />}
          disabled={uploading} onClick={() => fileRef.current?.click()}>
          {uploading ? 'Validando…' : 'Subir .cwpkg'}
        </Button>
      </Paper>
      {notice && (
        <Alert severity="success" onClose={() => setNotice(null)} sx={{ mb: 2 }}>
          {notice.text}
          {notice.warnings && notice.warnings.length > 0 && (
            <Box component="ul" sx={{ m: 0, mt: 1, pl: 2.5 }}>
              {notice.warnings.slice(0, 8).map((w) => (
                <li key={w}>
                  <Typography variant="caption">{w}</Typography>
                </li>
              ))}
              {notice.warnings.length > 8 && <Typography variant="caption">… y {notice.warnings.length - 8} avisos más</Typography>}
            </Box>
          )}
        </Alert>
      )}
      <Tabs value={view} onChange={(_, v) => setView(v)} sx={{ mb: 2 }}>
        <Tab value="paquetes" label={`Catálogo (${rows?.length ?? 0})`} />
        <Tab value="instalaciones" label={`Instalaciones (${installs.length})`} />
        <Tab value="mcp" label={`Conectores MCP comunes (${catalog.length})`} />
      </Tabs>
      {view === 'paquetes' &&
        (!rows ? (
          <CircularProgress />
        ) : rows.length === 0 ? (
          <Alert severity="info">Aún no hay paquetes. Sube un .cwpkg para dar de alta una empresa virtual.</Alert>
        ) : (
          <Paper variant="outlined">
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Paquete</TableCell>
                  <TableCell>Versión</TableCell>
                  <TableCell>Empresa</TableCell>
                  <TableCell>Departamentos</TableCell>
                  <TableCell align="right">Tamaño</TableCell>
                  <TableCell align="right">Instalado en</TableCell>
                  <TableCell />
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((r) => (
                  <TableRow key={r.id} hover>
                    <TableCell>
                      <Typography variant="body2" fontWeight={600}>
                        {r.nombre}{' '}
                        {r.firmado && (
                          <Tooltip title="Firmado por Cognition Workers">
                            <VerifiedIcon fontSize="inherit" color="success" sx={{ verticalAlign: 'middle' }} />
                          </Tooltip>
                        )}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {r.paquete} · {r.tipo === 'company' ? 'empresa' : 'complemento'}
                      </Typography>
                    </TableCell>
                    <TableCell>{r.version}</TableCell>
                    <TableCell>{r.empresa?.nombre || r.empresa?.slug || '—'}</TableCell>
                    <TableCell>
                      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                        {r.departamentos.map((d) => (
                          <DepartmentChip key={d.slug} color={d.color || '#3D5AFE'} label={d.label || d.name} compact />
                        ))}
                      </Box>
                    </TableCell>
                    <TableCell align="right">{kb(r.tamano)}</TableCell>
                    <TableCell align="right">{r.instalaciones ?? 0}</TableCell>
                    <TableCell align="right">
                      <Button size="small" variant="outlined" onClick={() => setSelected(r)}>
                        Instalar…
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
        ))}
      {view === 'instalaciones' && (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Fecha</TableCell>
                <TableCell>Empresa</TableCell>
                <TableCell>Paquete</TableCell>
                <TableCell>Cambios</TableCell>
                <TableCell>Estado</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {installs.map((i) => (
                <TableRow key={i.id} hover>
                  <TableCell>{i.fecha ? new Date(i.fecha).toLocaleString('es-ES') : '—'}</TableCell>
                  <TableCell>{i.empresa}</TableCell>
                  <TableCell>
                    {i.paquete} {i.version_anterior ? `${i.version_anterior} → ` : ''}
                    <strong>{i.version}</strong>
                  </TableCell>
                  <TableCell>
                    <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                      {Object.entries(i.resumen?.acciones || {}).map(([k, v]) => (
                        <Chip key={k} size="small" label={`${ACTION_LABEL[k as PackageAction] ?? k}: ${v}`}
                          color={ACTION_COLOR[k as PackageAction] ?? 'default'} variant="outlined" />
                      ))}
                    </Box>
                  </TableCell>
                  <TableCell>
                    <Chip size="small" label={i.estado} color={i.estado === 'aplicado' ? 'success' : 'default'} />
                  </TableCell>
                  <TableCell align="right">
                    {i.estado === 'aplicado' && (
                      <Button size="small" startIcon={<UndoIcon />} onClick={() => void rollback(i)}>
                        Revertir
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
      {view === 'mcp' && (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Conector</TableCell>
                <TableCell>Endpoint</TableCell>
                <TableCell align="right">Tools</TableCell>
                <TableCell>Origen</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {catalog.map((m) => (
                <TableRow key={m.slug}>
                  <TableCell>
                    <Typography variant="body2" fontWeight={600}>
                      {m.nombre}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {m.slug} {m.dominio ? `· ${m.dominio}` : ''}
                    </Typography>
                  </TableCell>
                  <TableCell>{m.endpoint || (m.simulado ? 'simulado' : '—')}</TableCell>
                  <TableCell align="right">{m.tools}</TableCell>
                  <TableCell>{m.origen || '—'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', p: 2 }}>
            Los conectores MCP son lo único que comparten las empresas: el código es común y cada empresa conecta sus
            propias credenciales.
          </Typography>
        </Paper>
      )}
      {selected && (
        <InstallDialog
          release={selected}
          tenants={tenants}
          onClose={() => setSelected(null)}
          onDone={(text) => {
            setSelected(null);
            setNotice({ text });
            load();
            setView('instalaciones');
          }}
          onError={onError}
        />
      )}
    </>
  );
}

function InstallDialog({
  release,
  tenants,
  onClose,
  onDone,
  onError,
}: {
  release: PackageRelease;
  tenants: AdminTenant[];
  onClose: () => void;
  onDone: (text: string) => void;
  onError: (m: string) => void;
}) {
  const [opts, setOpts] = useState<InstallOptions>({
    empresa: release.empresa?.slug || '',
    sobrescribir: false,
    agentes_activos: true,
  });
  const [preview, setPreview] = useState<PackagePreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<'cambios' | 'todo'>('cambios');
  const [custom, setCustom] = useState(!release.empresa?.slug && tenants.length === 0);
  const isNewTenant = Boolean(opts.empresa) && !tenants.some((t) => t.slug === opts.empresa);

  const run = useCallback(async () => {
    setBusy(true);
    try {
      setPreview(await workspaceApi.previewPackage(release.id, opts));
    } catch (e) {
      setPreview(null);
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }, [release.id, opts, onError]);

  useEffect(() => {
    const t = setTimeout(() => void run(), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [opts.empresa, opts.sobrescribir]);

  const install = async () => {
    setBusy(true);
    try {
      const res = await workspaceApi.installPackage(release.id, opts);
      const a = res.instalacion.resumen?.acciones || {};
      onDone(
        `${release.nombre} ${release.version} instalado en ${res.instalacion.empresa}: ` +
          `${a.nuevo || 0} nuevos, ${a.actualizar || 0} actualizados, ${(a.conflicto || 0) + (a.personalizado || 0)} personalizaciones conservadas, ` +
          `${res.documentos_escritos} documentos.`,
      );
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  const items = useMemo(
    () => (preview?.elementos || []).filter((i) => filter === 'todo' || !['sin_cambios'].includes(i.accion)),
    [preview, filter],
  );
  const acciones = preview?.resumen.acciones || {};

  return (
    <Dialog open onClose={busy ? undefined : onClose} maxWidth="lg" fullWidth>
      <DialogTitle>
        Instalar {release.nombre} <Typography component="span" color="text.secondary">v{release.version}</Typography>
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <TextField
            select={!custom}
            label="Empresa de destino"
            value={opts.empresa}
            onChange={(e) => {
              if (e.target.value === '__otra__') {
                setCustom(true);
                setOpts((o) => ({ ...o, empresa: '' }));
                return;
              }
              setOpts((o) => ({ ...o, empresa: custom ? e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') : e.target.value }));
            }}
            sx={{ minWidth: 260 }}
            helperText={isNewTenant ? 'No existe: se creará una empresa nueva con este identificador' : 'Se actualiza con merge versionado'}
          >
            {release.empresa?.slug && !tenants.some((t) => t.slug === release.empresa.slug) && (
              <MenuItem value={release.empresa.slug}>{release.empresa.nombre || release.empresa.slug} (nueva)</MenuItem>
            )}
            {tenants.map((t) => (
              <MenuItem key={t.id} value={t.slug}>
                {t.nombre} · {t.slug}
              </MenuItem>
            ))}
            <MenuItem value="__otra__">Otra empresa nueva…</MenuItem>
          </TextField>
          {isNewTenant && (
            <>
              <TextField label="Email del responsable (opcional)" value={opts.responsable_email || ''}
                onChange={(e) => setOpts((o) => ({ ...o, responsable_email: e.target.value }))} sx={{ minWidth: 240 }}
                helperText="Será el administrador de la empresa" />
              <TextField label="Contraseña inicial" type="password" value={opts.responsable_password || ''}
                onChange={(e) => setOpts((o) => ({ ...o, responsable_password: e.target.value }))}
                helperText="Solo si el usuario no existe" />
            </>
          )}
        </Box>
        <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap' }}>
          <FormControlLabel
            control={<Switch checked={Boolean(opts.sobrescribir)} onChange={(e) => setOpts((o) => ({ ...o, sobrescribir: e.target.checked }))} />}
            label="Sobrescribir personalizaciones y elementos existentes"
          />
          <FormControlLabel
            control={<Switch checked={opts.agentes_activos !== false} onChange={(e) => setOpts((o) => ({ ...o, agentes_activos: e.target.checked }))} />}
            label="Agentes nuevos activos (trabajan 24/7)"
          />
        </Box>
        {busy && !preview && <CircularProgress />}
        {preview && (
          <>
            <Alert severity={acciones.conflicto ? 'warning' : 'info'}>
              {preview.empresa_nueva
                ? `Se creará la empresa «${preview.empresa}» con todo el contenido del paquete.`
                : preview.version_instalada === release.version
                  ? `Reinstalación de la misma versión (${release.version}): solo se aplican las diferencias.`
                  : preview.version_instalada
                  ? `Actualización de ${preview.version_instalada} a ${release.version}.`
                  : 'Primera instalación de este paquete en la empresa.'}{' '}
              Antes de aplicar se guarda un diario para poder revertir. Nada se borra.
            </Alert>
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              {(Object.keys(acciones) as PackageAction[]).map((k) => (
                <Chip key={k} label={`${ACTION_LABEL[k] ?? k}: ${acciones[k]}`} color={ACTION_COLOR[k] ?? 'default'} />
              ))}
            </Box>
            {preview.avisos.length > 0 && (
              <Alert severity="warning" sx={{ maxHeight: 140, overflow: 'auto', '& .MuiAlert-message': { width: '100%' } }}>
                <Box component="ul" sx={{ m: 0, pl: 2 }}>
                  {preview.avisos.slice(0, 30).map((w) => (
                    <li key={w}>
                      <Typography variant="caption">{w}</Typography>
                    </li>
                  ))}
                </Box>
              </Alert>
            )}
            <Box sx={{ display: 'flex', alignItems: 'center' }}>
              <Typography variant="subtitle2">Elementos</Typography>
              <TextField select size="small" value={filter} onChange={(e) => setFilter(e.target.value as 'cambios' | 'todo')} sx={{ ml: 'auto', width: 200 }}>
                <MenuItem value="cambios">Solo cambios</MenuItem>
                <MenuItem value="todo">Todo</MenuItem>
              </TextField>
            </Box>
            <Paper variant="outlined" sx={{ maxHeight: 360, overflow: 'auto' }}>
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    <TableCell>Tipo</TableCell>
                    <TableCell>Elemento</TableCell>
                    <TableCell>Departamento</TableCell>
                    <TableCell>Acción</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {items.slice(0, 500).map((i) => (
                    <TableRow key={i.clave + i.accion}>
                      <TableCell>{i.tipo}</TableCell>
                      <TableCell>
                        {i.nombre}
                        {i.detalle && (
                          <Typography variant="caption" color="text.secondary" display="block">
                            {i.detalle}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell>{i.departamento || (i.tipo === 'mcp' ? 'común' : 'empresa')}</TableCell>
                      <TableCell>
                        <Chip size="small" label={ACTION_LABEL[i.accion] ?? i.accion} color={ACTION_COLOR[i.accion] ?? 'default'} variant="outlined" />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {items.length > 500 && (
                <Typography variant="caption" sx={{ p: 1, display: 'block' }}>
                  … y {items.length - 500} elementos más
                </Typography>
              )}
            </Paper>
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={() => void install()} disabled={busy || !preview || !opts.empresa}>
          {busy && preview ? 'Instalando…' : preview?.empresa_nueva ? 'Crear empresa e instalar' : 'Instalar'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
