import { useCallback, useEffect, useMemo, useState } from 'react';
import { Autocomplete, Box, MenuItem, TextField, Typography } from '@mui/material';
import { SxProps, Theme } from '@mui/material/styles';
import { apiService } from '../../services/api';
import { AgentAccessGrant } from '../../types/platform';
import { CorporateButton, CorporateTextField } from '../../components/ui';
import { formatRoleLabel } from '../../constants/roleLabels';
import { colors, typeScale } from '../../theme/designTokens';
import { corporatePickerFieldSx } from '../../theme/corporateFieldStyles';

type Props = {
  slug: string;
  canEdit: boolean;
};

type RoleRow = { id: string; name: string };
type UserRow = { id: string; email: string; display_name: string };

function userLabel(u: UserRow): string {
  const name = (u.display_name || '').trim();
  return name ? `${name} (${u.email})` : u.email;
}

export function AgentAccessEditor({ slug, canEdit }: Props) {
  const [grants, setGrants] = useState<AgentAccessGrant[]>([]);
  const [roles, setRoles] = useState<RoleRow[]>([]);
  const [userOptions, setUserOptions] = useState<UserRow[]>([]);
  const [userQuery, setUserQuery] = useState('');
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [ptype, setPtype] = useState<'role' | 'user'>('role');
  const [selectedRoles, setSelectedRoles] = useState<RoleRow[]>([]);
  const [selectedUsers, setSelectedUsers] = useState<UserRow[]>([]);
  const [level, setLevel] = useState<'use' | 'edit'>('use');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const loadGrantsAndRoles = useCallback(async () => {
    const [access, roleList] = await Promise.all([
      apiService.getAgentAccess(slug),
      apiService.listRolesPicker(),
    ]);
    setGrants(access);
    setRoles(roleList);
  }, [slug]);

  useEffect(() => {
    loadGrantsAndRoles().catch(() => setError('No se ha podido cargar el acceso.'));
  }, [loadGrantsAndRoles]);

  useEffect(() => {
    if (ptype !== 'user') return;
    setLoadingUsers(true);
    const t = window.setTimeout(() => {
      apiService
        .searchUsersPicker(userQuery.trim() || undefined)
        .then(setUserOptions)
        .catch(() => setUserOptions([]))
        .finally(() => setLoadingUsers(false));
    }, 280);
    return () => window.clearTimeout(t);
  }, [ptype, userQuery]);

  const grantedRoleIds = useMemo(
    () => new Set(grants.filter((g) => g.principal_type === 'role').map((g) => g.principal_id)),
    [grants],
  );
  const grantedUserIds = useMemo(
    () => new Set(grants.filter((g) => g.principal_type === 'user').map((g) => g.principal_id)),
    [grants],
  );

  const availableRoles = useMemo(
    () => roles.filter((r) => !grantedRoleIds.has(r.id)),
    [roles, grantedRoleIds],
  );
  const availableUsers = useMemo(
    () => userOptions.filter((u) => !grantedUserIds.has(u.id)),
    [userOptions, grantedUserIds],
  );

  const persist = async (next: AgentAccessGrant[]) => {
    setSaving(true);
    setError('');
    try {
      const saved = await apiService.putAgentAccess(
        slug,
        next.map((g) => ({
          principal_type: g.principal_type,
          principal_id: g.principal_id,
          level: g.level,
        })),
      );
      setGrants(saved);
      setSelectedRoles([]);
      setSelectedUsers([]);
    } catch {
      setError('No se ha podido guardar el acceso.');
    } finally {
      setSaving(false);
    }
  };

  const addSelection = () => {
    const additions: AgentAccessGrant[] = [];
    if (ptype === 'role') {
      for (const role of selectedRoles) {
        if (grantedRoleIds.has(role.id)) continue;
        additions.push({
          id: `role-${role.id}`,
          principal_type: 'role',
          principal_id: role.id,
          principal_label: formatRoleLabel(role.name),
          level,
        });
      }
    } else {
      for (const user of selectedUsers) {
        if (grantedUserIds.has(user.id)) continue;
        additions.push({
          id: `user-${user.id}`,
          principal_type: 'user',
          principal_id: user.id,
          principal_label: userLabel(user),
          level,
        });
      }
    }
    if (additions.length === 0) return;
    const merged = [...grants];
    for (const row of additions) {
      const idx = merged.findIndex(
        (g) => g.principal_type === row.principal_type && g.principal_id === row.principal_id,
      );
      if (idx >= 0) merged[idx] = { ...merged[idx], level: row.level };
      else merged.push(row);
    }
    void persist(merged);
  };

  const removeGrant = (grant: AgentAccessGrant) => {
    persist(
      grants.filter(
        (g) => !(g.principal_type === grant.principal_type && g.principal_id === grant.principal_id),
      ),
    );
  };

  const pickerSx = [
    corporatePickerFieldSx,
    { minWidth: 220, flex: '1 1 220px' },
  ] as SxProps<Theme>;

  return (
    <Box sx={{ mb: 3 }}>
      {error && (
        <Typography sx={{ fontSize: typeScale.body, color: colors.error.main, mb: 1 }}>{error}</Typography>
      )}
      {grants.length === 0 ? (
        <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary, mb: 1.5 }}>
          Sin asignaciones. Solo super admin y administrador de plataforma pueden usarlo; asigna roles o usuarios para el resto.
        </Typography>
      ) : (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, mb: 1.5 }}>
          {grants.map((g) => (
            <Box
              key={`${g.principal_type}-${g.principal_id}`}
              sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}
            >
              <Typography sx={{ fontSize: typeScale.body, color: colors.text.primary }}>
                {g.principal_type === 'role' ? 'Rol' : 'Usuario'} · {g.principal_label} · {g.level}
              </Typography>
              {canEdit && (
                <CorporateButton size="small" variant="text" onClick={() => removeGrant(g)} disabled={saving}>
                  Quitar
                </CorporateButton>
              )}
            </Box>
          ))}
        </Box>
      )}
      {canEdit && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'flex-start' }}>
            <CorporateTextField
              select
              size="small"
              label="Tipo"
              value={ptype}
              onChange={(e) => {
                setPtype(e.target.value as 'role' | 'user');
                setSelectedRoles([]);
                setSelectedUsers([]);
                setUserQuery('');
              }}
              sx={{ minWidth: 120 }}
            >
              <MenuItem value="role">Rol</MenuItem>
              <MenuItem value="user">Usuario</MenuItem>
            </CorporateTextField>
            <CorporateTextField
              select
              size="small"
              label="Nivel"
              value={level}
              onChange={(e) => setLevel(e.target.value as 'use' | 'edit')}
              sx={{ minWidth: 120 }}
            >
              <MenuItem value="use">Usar</MenuItem>
              <MenuItem value="edit">Editar</MenuItem>
            </CorporateTextField>
          </Box>
          {ptype === 'role' ? (
            <Autocomplete
              multiple
              disableCloseOnSelect
              options={availableRoles}
              loading={false}
              getOptionLabel={(r) => formatRoleLabel(r.name)}
              isOptionEqualToValue={(a, b) => a.id === b.id}
              value={selectedRoles}
              onChange={(_, v) => setSelectedRoles(v)}
              renderInput={(params) => (
                <TextField
                  {...params}
                  label="Roles (multiselección)"
                  placeholder="Buscar y elegir uno o varios roles…"
                  size="small"
                  sx={pickerSx}
                />
              )}
            />
          ) : (
            <Autocomplete
              multiple
              disableCloseOnSelect
              filterOptions={(x) => x}
              options={availableUsers}
              loading={loadingUsers}
              getOptionLabel={userLabel}
              isOptionEqualToValue={(a, b) => a.id === b.id}
              value={selectedUsers}
              onChange={(_, v) => setSelectedUsers(v)}
              onInputChange={(_, v) => setUserQuery(v)}
              renderInput={(params) => (
                <TextField
                  {...params}
                  label="Usuarios (multiselección)"
                  placeholder="Buscar por nombre o email…"
                  size="small"
                  sx={pickerSx}
                />
              )}
            />
          )}
          <Box>
            <CorporateButton
              size="small"
              onClick={addSelection}
              disabled={
                saving ||
                (ptype === 'role' ? selectedRoles.length === 0 : selectedUsers.length === 0)
              }
            >
              Añadir selección
            </CorporateButton>
          </Box>
        </Box>
      )}
    </Box>
  );
}
