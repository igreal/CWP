import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  MenuItem,
  TableCell,
  TableRow,
  Typography,
} from '@mui/material';
import PersonAddIcon from '@mui/icons-material/PersonAdd';
import EditIcon from '@mui/icons-material/Edit';
import LinkIcon from '@mui/icons-material/Link';
import LockResetIcon from '@mui/icons-material/LockReset';
import PersonOffIcon from '@mui/icons-material/PersonOff';
import PeopleOutlineIcon from '@mui/icons-material/PeopleOutline';
import { apiService } from '../../services/api';
import { User, Role } from '../../types';
import {
  PageContentSection,
  PageToolbar,
  CorporateTable,
  CorporateTableChip,
  CorporateToolbarSearchField,
  ClearFiltersButton,
  RefreshButton,
  buildSortColumn,
  SkeletonLoader,
  EmptyState,
  CORPORATE_TABLE_MULTILINE_CLASS,
  CorporateTableEmptyCell,
  CorporateTableActionsCell,
  CorporateTableRowMenu,
  CorporateTextField,
  CorporateButton,
} from '../../components/ui';
import { CorporateDialog, CorporateConfirmDialog } from '../../components/ui/dialog';
import { useClientTablePagination } from '../../hooks/useClientTablePagination';
import { useTableSort } from '../../hooks/useTableSort';
import { booleanActivoIntent, roleNameIntent } from '../../utils/tableChipUtils';
import { validatePassword } from '../../utils/passwordValidator';
import type { CorporateTableColumn } from '../../components/ui/CorporateTableHeader';

const ROLE_LABELS: Record<string, string> = {
  super_admin: 'Super Admin',
  admin: 'Administrador',
  operador: 'Operador',
  operador_npl: 'Operador',
  auditor: 'Auditor',
};

type UserSortKey = 'display_name' | 'email' | 'role_name' | 'is_active';

function formatRoleLabel(roleName?: string | null): string {
  if (!roleName) return '—';
  return ROLE_LABELS[roleName] || roleName;
}

interface UserFormState {
  email: string;
  first_name: string;
  last_name: string;
  password: string;
  role_id: string;
  is_active: boolean;
}

const emptyForm = (roleId = ''): UserFormState => ({
  email: '',
  first_name: '',
  last_name: '',
  password: '',
  role_id: roleId,
  is_active: true,
});

export interface UsersTabPanelProps {
  canEdit: boolean;
}

export function UsersTabPanel({ canEdit }: UsersTabPanelProps) {
  const [users, setUsers] = useState<User[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogMode, setDialogMode] = useState<'create' | 'edit'>('create');
  const [selectedUser, setSelectedUser] = useState<User | null>(null);
  const [form, setForm] = useState<UserFormState>(emptyForm());
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetPassword, setResetPassword] = useState('');
  const [resetError, setResetError] = useState('');
  const [deactivateOpen, setDeactivateOpen] = useState(false);
  const [deactivateTarget, setDeactivateTarget] = useState<User | null>(null);
  const [notice, setNotice] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const [u, r] = await Promise.all([
        apiService.listUsers({ page: 1, per_page: 100, q: search.trim() || undefined }),
        apiService.listRoles(),
      ]);
      setUsers(u.items);
      setRoles(r.filter((role) => role.is_active));
    } catch {
      setError('No se pudo cargar la lista de usuarios.');
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    const timer = window.setTimeout(loadData, search.trim() ? 300 : 0);
    return () => window.clearTimeout(timer);
  }, [loadData, search]);

  const filteredUsers = useMemo(() => {
    if (!roleFilter) return users;
    return users.filter((u) => u.role_id === roleFilter);
  }, [roleFilter, users]);

  const { orderBy, order, handleSort, sortedItems } = useTableSort<User, UserSortKey>(
    filteredUsers,
    (a, b, key, ord) => {
      const dir = ord === 'asc' ? 1 : -1;
      let cmp = 0;
      switch (key) {
        case 'display_name':
          cmp = a.display_name.localeCompare(b.display_name);
          break;
        case 'email':
          cmp = a.email.localeCompare(b.email);
          break;
        case 'role_name':
          cmp = (a.role_name || '').localeCompare(b.role_name || '');
          break;
        case 'is_active':
          cmp = Number(a.is_active) - Number(b.is_active);
          break;
        default:
          cmp = 0;
      }
      return cmp * dir;
    },
    { orderBy: 'display_name', order: 'asc' },
  );

  const tablePagination = useClientTablePagination(sortedItems, {
    resetPageOn: [search, roleFilter, orderBy, order],
  });

  const columns = useMemo((): CorporateTableColumn[] => {
    const onSort = (key: string) => handleSort(key as UserSortKey);
    const cols: CorporateTableColumn[] = [
      buildSortColumn('display_name', 'Usuario', orderBy, order, onSort),
      buildSortColumn('role_name', 'Rol', orderBy, order, onSort, { align: 'center' }),
      buildSortColumn('is_active', 'Estado', orderBy, order, onSort, { align: 'center' }),
    ];
    if (canEdit) cols.push({ id: 'acciones', label: 'Acciones', align: 'center' });
    return cols;
  }, [canEdit, handleSort, order, orderBy]);

  const openCreate = () => {
    setDialogMode('create');
    setSelectedUser(null);
    setForm(emptyForm(roles[0]?.id ?? ''));
    setFormError('');
    setDialogOpen(true);
  };

  const openEdit = (user: User) => {
    setDialogMode('edit');
    setSelectedUser(user);
    setForm({
      email: user.email,
      first_name: user.first_name ?? '',
      last_name: user.last_name ?? '',
      password: '',
      role_id: user.role_id ?? roles[0]?.id ?? '',
      is_active: user.is_active,
    });
    setFormError('');
    setDialogOpen(true);
  };

  const handleSave = async () => {
    setFormError('');
    if (!form.email.trim()) {
      setFormError('El email es obligatorio.');
      return;
    }
    if (!form.role_id) {
      setFormError('Selecciona un rol.');
      return;
    }
    if (dialogMode === 'create' && form.password) {
      const pwdCheck = validatePassword(form.password);
      if (!pwdCheck.isValid) {
        setFormError(pwdCheck.errors[0]);
        return;
      }
    }

    try {
      setSaving(true);
      if (dialogMode === 'create') {
        await apiService.createUser({
          email: form.email.trim(),
          password: form.password || undefined,
          role_id: form.role_id,
          first_name: form.first_name.trim() || undefined,
          last_name: form.last_name.trim() || undefined,
        });
        if (!form.password) setNotice('Usuario creado. Se le ha enviado un enlace de acceso por correo.');
      } else if (selectedUser) {
        await apiService.updateUser(selectedUser.id, {
          email: form.email.trim(),
          first_name: form.first_name.trim() || undefined,
          last_name: form.last_name.trim() || undefined,
          role_id: form.role_id,
          is_active: form.is_active,
        });
      }
      setDialogOpen(false);
      await loadData();
    } catch (err: unknown) {
      const msg =
        err && typeof err === 'object' && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null;
      setFormError(typeof msg === 'string' ? msg : 'No se pudo guardar el usuario.');
    } finally {
      setSaving(false);
    }
  };

  const handleResetPassword = async () => {
    if (!selectedUser) return;
    const pwdCheck = validatePassword(resetPassword);
    if (!pwdCheck.isValid) {
      setResetError(pwdCheck.errors[0]);
      return;
    }
    try {
      setSaving(true);
      await apiService.resetUserPassword(selectedUser.id, resetPassword);
      setResetOpen(false);
      setResetPassword('');
      setResetError('');
    } catch {
      setResetError('No se pudo restablecer la contraseña.');
    } finally {
      setSaving(false);
    }
  };

  const handleResendMagicLink = async (user: User) => {
    setNotice('');
    setError('');
    try {
      const res = await apiService.resendMagicLink(user.id);
      setNotice(
        res.sent
          ? `Enlace de acceso enviado a ${user.email}.`
          : res.dev_link
            ? `Sin SMTP: enlace de ${user.email} → ${res.dev_link}`
            : `No se pudo enviar el correo a ${user.email} (revisa el SMTP de Integraciones).`,
      );
    } catch {
      setError('No se pudo generar el enlace de acceso.');
    }
  };

  const handleDeactivate = async () => {
    if (!deactivateTarget) return;
    try {
      setSaving(true);
      await apiService.deactivateUser(deactivateTarget.id, 'Desactivado desde consola');
      setDeactivateOpen(false);
      setDeactivateTarget(null);
      await loadData();
    } catch {
      setError('No se pudo desactivar el usuario.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageToolbar sx={{ mb: 2, flexShrink: 0 }}>
        <CorporateToolbarSearchField
          value={search}
          onChange={setSearch}
          placeholder="Buscar usuarios…"
        />
        <CorporateTextField
          select
          size="small"
          label="Rol"
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          sx={{ minWidth: 180 }}
        >
          <MenuItem value="">Todos los roles</MenuItem>
          {roles.map((r) => (
            <MenuItem key={r.id} value={r.id}>
              {formatRoleLabel(r.name)}
            </MenuItem>
          ))}
        </CorporateTextField>
        <ClearFiltersButton
          visible={Boolean(search.trim() || roleFilter)}
          onClick={() => {
            setSearch('');
            setRoleFilter('');
          }}
        />
        <RefreshButton onClick={loadData} disabled={loading} />
        {canEdit ? (
          <Box sx={{ ml: 'auto' }}>
            <CorporateButton colorVariant="primary" size="small" startIcon={<PersonAddIcon />} onClick={openCreate}>
              Crear usuario
            </CorporateButton>
          </Box>
        ) : null}
      </PageToolbar>

      {error && <Alert severity="error" sx={{ mb: 2, flexShrink: 0 }}>{error}</Alert>}
      {notice && <Alert severity="success" sx={{ mb: 2, flexShrink: 0 }} onClose={() => setNotice('')}>{notice}</Alert>}

      {loading ? (
        <SkeletonLoader variant="table" count={6} columns={canEdit ? 4 : 3} />
      ) : (
        <PageContentSection title="Usuarios" flex>
          <CorporateTable
            fillHeight
            columns={columns}
            pagination={{
              count: tablePagination.count,
              page: tablePagination.page,
              onPageChange: tablePagination.handleChangePage,
              rowsPerPage: tablePagination.rowsPerPage,
              onRowsPerPageChange: tablePagination.handleChangeRowsPerPage,
            }}
          >
            {tablePagination.paginatedItems.length === 0 ? (
              <TableRow>
                <CorporateTableEmptyCell colSpan={columns.length}>
                  <EmptyState
                    icon={<PeopleOutlineIcon sx={{ fontSize: 40 }} />}
                    title={search.trim() || roleFilter ? 'Sin resultados' : 'No hay usuarios'}
                    description={
                      search.trim() || roleFilter
                        ? 'Prueba con otros filtros o limpia la búsqueda.'
                        : 'Crea el primer usuario de la plataforma.'
                    }
                    actionLabel={canEdit && !search.trim() && !roleFilter ? 'Crear usuario' : undefined}
                    onAction={canEdit && !search.trim() && !roleFilter ? openCreate : undefined}
                  />
                </CorporateTableEmptyCell>
              </TableRow>
            ) : (
              tablePagination.paginatedItems.map((u) => (
                <TableRow key={u.id} hover className={CORPORATE_TABLE_MULTILINE_CLASS}>
                  <TableCell>
                    <Typography variant="subtitle2" component="div" sx={{ fontWeight: 600 }}>
                      {u.display_name}
                    </Typography>
                    <Typography variant="body2" component="div" color="text.secondary">
                      {u.email}
                    </Typography>
                  </TableCell>
                  <TableCell align="center">
                    <CorporateTableChip
                      label={formatRoleLabel(u.role_name)}
                      intent={roleNameIntent(u.role_name)}
                    />
                  </TableCell>
                  <TableCell align="center">
                    <CorporateTableChip
                      label={u.is_active ? 'Activo' : 'Inactivo'}
                      intent={booleanActivoIntent(u.is_active)}
                    />
                  </TableCell>
                  {canEdit ? (
                    <CorporateTableActionsCell>
                      <CorporateTableRowMenu
                        items={[
                          {
                            id: 'edit',
                            label: 'Editar',
                            icon: <EditIcon fontSize="small" />,
                            onClick: () => openEdit(u),
                          },
                          {
                            id: 'magic-link',
                            label: 'Reenviar enlace de acceso',
                            icon: <LinkIcon fontSize="small" />,
                            onClick: () => handleResendMagicLink(u),
                          },
                          {
                            id: 'reset',
                            label: 'Restablecer contraseña',
                            icon: <LockResetIcon fontSize="small" />,
                            onClick: () => {
                              setSelectedUser(u);
                              setResetPassword('');
                              setResetError('');
                              setResetOpen(true);
                            },
                          },
                          ...(u.is_active
                            ? [
                                {
                                  id: 'deactivate',
                                  label: 'Desactivar',
                                  icon: <PersonOffIcon fontSize="small" />,
                                  destructive: true,
                                  onClick: () => {
                                    setDeactivateTarget(u);
                                    setDeactivateOpen(true);
                                  },
                                },
                              ]
                            : []),
                        ]}
                      />
                    </CorporateTableActionsCell>
                  ) : null}
                </TableRow>
              ))
            )}
          </CorporateTable>
        </PageContentSection>
      )}

      <CorporateDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title={dialogMode === 'create' ? 'Crear usuario' : 'Editar usuario'}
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
          label="Email"
          type="email"
          fullWidth
          value={form.email}
          onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
          sx={{ mb: 2 }}
        />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2, mb: 2 }}>
          <CorporateTextField
            label="Nombre"
            value={form.first_name}
            onChange={(e) => setForm((f) => ({ ...f, first_name: e.target.value }))}
          />
          <CorporateTextField
            label="Apellidos"
            value={form.last_name}
            onChange={(e) => setForm((f) => ({ ...f, last_name: e.target.value }))}
          />
        </Box>
        <CorporateTextField
          select
          label="Rol"
          fullWidth
          value={form.role_id}
          onChange={(e) => setForm((f) => ({ ...f, role_id: e.target.value }))}
          sx={{ mb: 2 }}
        >
          {roles.map((r) => (
            <MenuItem key={r.id} value={r.id}>
              {formatRoleLabel(r.name)}
            </MenuItem>
          ))}
        </CorporateTextField>
        {dialogMode === 'create' ? (
          <CorporateTextField
            label="Contraseña temporal"
            type="password"
            fullWidth
            value={form.password}
            onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
            helperText="Vacío = sin contraseña: el usuario entra con un enlace de acceso enviado a su correo"
          />
        ) : (
          <CorporateTextField
            select
            label="Estado"
            fullWidth
            value={form.is_active ? 'active' : 'inactive'}
            onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.value === 'active' }))}
          >
            <MenuItem value="active">Activo</MenuItem>
            <MenuItem value="inactive">Inactivo</MenuItem>
          </CorporateTextField>
        )}
      </CorporateDialog>

      <CorporateDialog
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        title="Restablecer contraseña"
        maxWidth="sm"
        actions={
          <>
            <CorporateButton colorVariant="cancel" onClick={() => setResetOpen(false)} disabled={saving}>
              Cancelar
            </CorporateButton>
            <CorporateButton colorVariant="primary" onClick={handleResetPassword} loading={saving}>
              Restablecer
            </CorporateButton>
          </>
        }
      >
        {resetError && <Alert severity="error" sx={{ mb: 2 }}>{resetError}</Alert>}
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Nueva contraseña para <strong>{selectedUser?.email}</strong>
        </Typography>
        <CorporateTextField
          label="Nueva contraseña"
          type="password"
          fullWidth
          value={resetPassword}
          onChange={(e) => setResetPassword(e.target.value)}
        />
      </CorporateDialog>

      <CorporateConfirmDialog
        open={deactivateOpen}
        onClose={() => setDeactivateOpen(false)}
        title="Desactivar usuario"
        confirmLabel="Desactivar"
        onConfirm={handleDeactivate}
        loading={saving}
        intent="delete"
      >
        ¿Desactivar a <strong>{deactivateTarget?.display_name}</strong>? No podrá iniciar sesión hasta reactivarlo.
      </CorporateConfirmDialog>
    </>
  );
}
