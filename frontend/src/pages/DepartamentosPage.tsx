/**
 * CWP 5.0 · Departamentos y marca: logo y color de la empresa, departamentos (color y rótulo)
 * y a qué departamento pertenece cada persona y con qué nivel.
 * La ven el superadmin y el administrador de la empresa.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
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
  IconButton,
  MenuItem,
  Paper,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import UploadIcon from '@mui/icons-material/Upload';
import { PageHeader, PageShell } from '../components/ui';
import { DepartmentChip, TenantLogo } from '../components/workspace/Workspace';
import { useWorkspace } from '../contexts/WorkspaceContext';
import {
  DepartmentInfo,
  LEVEL_LABEL,
  MemberInfo,
  MemberLevel,
  fileToDataUrl,
  workspaceApi,
} from '../services/workspaceApi';
import { errorMessage } from '../utils/errorMessage';

const COLOR_RE = /^#[0-9a-fA-F]{6}$/;

export function DepartamentosPage() {
  const { info, isCompanyAdmin, reload } = useWorkspace();
  const [error, setError] = useState('');
  const [ok, setOk] = useState('');

  if (!info) {
    return (
      <PageShell>
        <CircularProgress />
      </PageShell>
    );
  }
  if (!isCompanyAdmin) {
    return (
      <PageShell>
        <Alert severity="warning">Solo el administrador de la empresa o el superadmin gestionan los departamentos.</Alert>
      </PageShell>
    );
  }
  return (
    <PageShell>
      <PageHeader
        eyebrow="Sistema"
        title="Departamentos y marca"
        subtitle="Cada departamento solo ve lo suyo y el conocimiento general de la empresa. Solo el superadmin cambia de empresa o de departamento."
      />
      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {ok && (
        <Alert severity="success" onClose={() => setOk('')} sx={{ mb: 2 }}>
          {ok}
        </Alert>
      )}
      <BrandSection onError={setError} onSaved={(m) => { setOk(m); void reload(); }} />
      <DepartmentsSection onError={setError} onSaved={(m) => { setOk(m); void reload(); }} />
      <MembersSection onError={setError} onSaved={setOk} />
    </PageShell>
  );
}

// ─────────────────────────── marca ───────────────────────────

function BrandSection({ onError, onSaved }: { onError: (m: string) => void; onSaved: (m: string) => void }) {
  const { info } = useWorkspace();
  const tenant = info?.tenant;
  const [logo, setLogo] = useState<string | null>(tenant?.logo ?? null);
  const [color, setColor] = useState(tenant?.brand_color || '#111111');
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setLogo(tenant?.logo ?? null);
    setColor(tenant?.brand_color || '#111111');
  }, [tenant?.logo, tenant?.brand_color]);

  if (!tenant) return null;

  const pick = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 512 * 1024) {
      onError('El logo no puede superar 512 KB');
      return;
    }
    setLogo(await fileToDataUrl(f));
  };

  const save = async () => {
    if (!COLOR_RE.test(color)) {
      onError('El color debe tener el formato #RRGGBB');
      return;
    }
    setBusy(true);
    try {
      await workspaceApi.setBranding({ logo: logo ?? '', brand_color: color });
      onSaved('Marca de la empresa guardada');
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Paper variant="outlined" sx={{ p: 3, mb: 3 }}>
      <Typography variant="h6" sx={{ mb: 2 }}>
        Marca de {tenant.name}
      </Typography>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 3, flexWrap: 'wrap' }}>
        <Box sx={{ p: 1.5, borderRadius: 2, border: 1, borderColor: 'divider', bgcolor: color }}>
          <TenantLogo src={logo} name={tenant.name} size={64} />
        </Box>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
          <input
            ref={fileRef}
            type="file"
            accept="image/png,image/svg+xml,image/jpeg,image/webp"
            hidden
            onChange={(e) => void pick(e.target.files?.[0])}
          />
          <Button startIcon={<UploadIcon />} variant="outlined" onClick={() => fileRef.current?.click()}>
            Subir logo
          </Button>
          {logo && (
            <Button color="inherit" onClick={() => setLogo(null)}>
              Quitar logo
            </Button>
          )}
          <TextField
            size="small"
            label="Color de marca"
            value={color}
            onChange={(e) => setColor(e.target.value)}
            sx={{ width: 150 }}
            InputProps={{
              endAdornment: (
                <input
                  type="color"
                  value={COLOR_RE.test(color) ? color : '#111111'}
                  onChange={(e) => setColor(e.target.value.toUpperCase())}
                  aria-label="Elegir color de marca"
                  style={{ width: 28, height: 28, border: 0, background: 'transparent', padding: 0 }}
                />
              ),
            }}
          />
          <Button variant="contained" onClick={save} disabled={busy}>
            Guardar marca
          </Button>
        </Box>
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
        PNG, SVG, JPEG o WebP de hasta 512 KB. El logo aparece en la barra lateral de todos los departamentos.
      </Typography>
    </Paper>
  );
}

// ─────────────────────────── departamentos ───────────────────────────

function DepartmentsSection({ onError, onSaved }: { onError: (m: string) => void; onSaved: (m: string) => void }) {
  const [rows, setRows] = useState<DepartmentInfo[] | null>(null);
  const [editing, setEditing] = useState<DepartmentInfo | 'new' | null>(null);

  const load = useCallback(() => {
    workspaceApi.departments().then(setRows).catch((e) => onError(errorMessage(e)));
  }, [onError]);
  useEffect(load, [load]);

  const remove = async (d: DepartmentInfo) => {
    if (!window.confirm(`¿Borrar el departamento «${d.name}»? Debe estar vacío de agentes; sus personas pasan al departamento por defecto.`)) return;
    try {
      await workspaceApi.deleteDepartment(d.id);
      onSaved(`Departamento «${d.name}» borrado`);
      load();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  return (
    <Paper variant="outlined" sx={{ p: 3, mb: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
        <Typography variant="h6">Departamentos</Typography>
        <Button sx={{ ml: 'auto' }} variant="contained" onClick={() => setEditing('new')}>
          Nuevo departamento
        </Button>
      </Box>
      {!rows ? (
        <CircularProgress />
      ) : (
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Rótulo</TableCell>
              <TableCell>Departamento</TableCell>
              <TableCell align="right">Agentes</TableCell>
              <TableCell align="right">Skills</TableCell>
              <TableCell align="right">Conocimiento propio</TableCell>
              <TableCell align="right">Personas</TableCell>
              <TableCell>Estado</TableCell>
              <TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((d) => (
              <TableRow key={d.id} hover>
                <TableCell>
                  <DepartmentChip color={d.color} label={d.label || d.name} />
                </TableCell>
                <TableCell>
                  <Typography variant="body2" fontWeight={600}>
                    {d.name}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {d.slug}
                  </Typography>
                </TableCell>
                <TableCell align="right">{d.counts?.agentes ?? '—'}</TableCell>
                <TableCell align="right">{d.counts?.skills ?? '—'}</TableCell>
                <TableCell align="right">{d.counts?.areas_conocimiento_propias ?? '—'}</TableCell>
                <TableCell align="right">{d.counts?.personas ?? '—'}</TableCell>
                <TableCell>
                  {d.is_default && <Chip size="small" label="Por defecto" sx={{ mr: 0.5 }} />}
                  {!d.active && <Chip size="small" label="Inactivo" color="warning" />}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  <Tooltip title="Editar">
                    <IconButton size="small" onClick={() => setEditing(d)}>
                      <EditOutlinedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                  {!d.is_default && (
                    <Tooltip title="Borrar">
                      <IconButton size="small" onClick={() => void remove(d)}>
                        <DeleteOutlineIcon fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      {editing && (
        <DepartmentDialog
          dept={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(m) => {
            setEditing(null);
            onSaved(m);
            load();
          }}
          onError={onError}
        />
      )}
    </Paper>
  );
}

function slugify(v: string): string {
  return v
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 63);
}

function DepartmentDialog({
  dept,
  onClose,
  onSaved,
  onError,
}: {
  dept: DepartmentInfo | null;
  onClose: () => void;
  onSaved: (m: string) => void;
  onError: (m: string) => void;
}) {
  const [form, setForm] = useState({
    name: dept?.name || '',
    slug: dept?.slug || '',
    color: dept?.color || '#3D5AFE',
    label: dept?.label || '',
    description: dept?.description || '',
    active: dept?.active ?? true,
    is_default: dept?.is_default ?? false,
  });
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }));

  const save = async () => {
    if (!COLOR_RE.test(form.color)) {
      onError('El color debe tener el formato #RRGGBB');
      return;
    }
    setBusy(true);
    try {
      if (dept) {
        await workspaceApi.updateDepartment(dept.id, {
          name: form.name,
          color: form.color,
          label: form.label,
          description: form.description,
          active: form.active,
          ...(form.is_default && !dept.is_default ? { is_default: true } : {}),
        });
        onSaved(`Departamento «${form.name}» guardado`);
      } else {
        await workspaceApi.createDepartment({
          slug: form.slug || slugify(form.name),
          name: form.name,
          color: form.color,
          label: form.label || undefined,
          description: form.description || undefined,
        });
        onSaved(`Departamento «${form.name}» creado`);
      }
    } catch (e) {
      onError(errorMessage(e));
      setBusy(false);
    }
  };

  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{dept ? `Editar ${dept.name}` : 'Nuevo departamento'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
        <TextField
          label="Nombre"
          value={form.name}
          onChange={(e) => {
            set('name', e.target.value);
            if (!dept) set('slug', slugify(e.target.value));
          }}
          autoFocus
        />
        {!dept && (
          <TextField label="Identificador" value={form.slug} onChange={(e) => set('slug', slugify(e.target.value))}
            helperText="Letras minúsculas, números y guiones. No se puede cambiar después." />
        )}
        <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
          <TextField
            label="Color"
            value={form.color}
            onChange={(e) => set('color', e.target.value)}
            sx={{ width: 160 }}
            InputProps={{
              endAdornment: (
                <input
                  type="color"
                  value={COLOR_RE.test(form.color) ? form.color : '#3D5AFE'}
                  onChange={(e) => set('color', e.target.value.toUpperCase())}
                  aria-label="Elegir color del departamento"
                  style={{ width: 28, height: 28, border: 0, background: 'transparent', padding: 0 }}
                />
              ),
            }}
          />
          <TextField label="Rótulo" value={form.label} onChange={(e) => set('label', e.target.value.slice(0, 40))}
            helperText="Texto corto de la franja (p. ej. FISCAL)" sx={{ flex: 1 }} />
        </Box>
        <Box>
          <Typography variant="caption" color="text.secondary">
            Vista previa
          </Typography>
          <Box sx={{ mt: 0.5 }}>
            <DepartmentChip color={COLOR_RE.test(form.color) ? form.color : '#3D5AFE'} label={(form.label || form.name || 'DEPARTAMENTO').toUpperCase()} />
          </Box>
        </Box>
        <TextField label="Descripción" value={form.description} onChange={(e) => set('description', e.target.value)} multiline minRows={2} />
        {dept && (
          <Box sx={{ display: 'flex', gap: 3 }}>
            <Box sx={{ display: 'flex', alignItems: 'center' }}>
              <Switch checked={form.active} disabled={dept.is_default} onChange={(e) => set('active', e.target.checked)} />
              <Typography variant="body2">Activo (sus agentes trabajan 24/7)</Typography>
            </Box>
            {!dept.is_default && (
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <Switch checked={form.is_default} onChange={(e) => set('is_default', e.target.checked)} />
                <Typography variant="body2">Por defecto</Typography>
              </Box>
            )}
          </Box>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button variant="contained" onClick={save} disabled={busy || !form.name.trim()}>
          Guardar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─────────────────────────── personas ───────────────────────────

function MembersSection({ onError, onSaved }: { onError: (m: string) => void; onSaved: (m: string) => void }) {
  const [rows, setRows] = useState<MemberInfo[] | null>(null);
  const [depts, setDepts] = useState<DepartmentInfo[]>([]);

  const load = useCallback(() => {
    workspaceApi.members().then(setRows).catch((e) => onError(errorMessage(e)));
    workspaceApi.departments().then(setDepts).catch(() => undefined);
  }, [onError]);
  useEffect(load, [load]);

  const update = async (m: MemberInfo, payload: { department?: string; level?: MemberLevel }) => {
    try {
      await workspaceApi.updateMember(m.user_id, payload);
      onSaved(`${m.name}: guardado`);
      load();
    } catch (e) {
      onError(errorMessage(e));
    }
  };

  return (
    <Paper variant="outlined" sx={{ p: 3 }}>
      <Typography variant="h6" sx={{ mb: 0.5 }}>
        Personas
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Cada persona pertenece a un único departamento y solo ve lo de ese departamento.
      </Typography>
      {!rows ? (
        <CircularProgress />
      ) : (
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Persona</TableCell>
              <TableCell>Departamento</TableCell>
              <TableCell>Nivel</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((m) => (
              <TableRow key={m.user_id} hover>
                <TableCell>
                  <Typography variant="body2" fontWeight={600}>
                    {m.name}
                    {m.is_owner && <Chip size="small" label="Propietario" sx={{ ml: 1 }} />}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {m.email}
                  </Typography>
                </TableCell>
                <TableCell sx={{ minWidth: 220 }}>
                  <TextField
                    select
                    size="small"
                    fullWidth
                    value={m.department?.id || ''}
                    onChange={(e) => void update(m, { department: e.target.value })}
                  >
                    {depts.map((d) => (
                      <MenuItem key={d.id} value={d.id}>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                          <Box sx={{ width: 12, height: 12, borderRadius: '3px', bgcolor: d.color }} />
                          {d.name}
                        </Box>
                      </MenuItem>
                    ))}
                  </TextField>
                </TableCell>
                <TableCell sx={{ minWidth: 220 }}>
                  <TextField
                    select
                    size="small"
                    fullWidth
                    value={m.level}
                    onChange={(e) => void update(m, { level: e.target.value as MemberLevel })}
                  >
                    {(Object.keys(LEVEL_LABEL) as MemberLevel[]).map((l) => (
                      <MenuItem key={l} value={l}>
                        {LEVEL_LABEL[l]}
                      </MenuItem>
                    ))}
                  </TextField>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Paper>
  );
}
