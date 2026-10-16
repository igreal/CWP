import { useCallback, useEffect, useState } from 'react';
import { Alert, Box, Tab, Tabs } from '@mui/material';
import { apiService } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, PageShell, KpiStrip } from '../components/ui';
import { pageContentFlexAreaSx, pageHeaderTabsSx } from '../theme/surfaceStyles';
import { UsersTabPanel } from './admin/UsersTabPanel';
import { RolesTabPanel } from './admin/RolesTabPanel';

type AdminTab = 'users' | 'roles';

export function UsuariosPage() {
  const { access } = useAuth();
  const [tab, setTab] = useState<AdminTab>('users');
  const [activeUsers, setActiveUsers] = useState(0);
  const [rolesCount, setRolesCount] = useState(0);

  const loadKpis = useCallback(async () => {
    try {
      const [users, roles] = await Promise.all([
        apiService.listUsers({ page: 1, per_page: 100 }),
        apiService.listRoles(),
      ]);
      setActiveUsers(users.items.filter((u) => u.is_active).length);
      setRolesCount(roles.length);
    } catch {
      /* KPIs opcionales */
    }
  }, []);

  useEffect(() => {
    loadKpis();
  }, [loadKpis]);

  const canEdit = Boolean(access?.permisos.manage_users || access?.permisos.admin);
  const canEditRoles = Boolean(access?.permisos.manage_roles || access?.permisos.admin);

  if (!access?.permisos.manage_users && !access?.permisos.admin) {
    return (
      <PageShell>
        <Alert severity="warning">No tienes permiso para acceder a Usuarios y roles.</Alert>
      </PageShell>
    );
  }

  return (
    <PageShell fullHeight>
      <PageHeader
        eyebrow="Sistema"
        title="Usuarios y roles"
        subtitle="Gestión de identidades y permisos RBAC de la plataforma Kiril."
        footer={
          <Tabs
            value={tab}
            onChange={(_, value: AdminTab) => setTab(value)}
            sx={pageHeaderTabsSx}
          >
            <Tab label="Usuarios" value="users" />
            <Tab label="Roles y permisos" value="roles" />
          </Tabs>
        }
      />

      <KpiStrip
        layout="grid"
        md={4}
        items={[
          { value: activeUsers, label: 'Usuarios activos' },
          { value: rolesCount, label: 'Roles definidos' },
          { value: 'RBAC', label: 'Modelo de permisos' },
        ]}
      />

      <Box sx={pageContentFlexAreaSx}>
        {tab === 'users' ? <UsersTabPanel canEdit={canEdit} /> : <RolesTabPanel canEdit={canEditRoles} />}
      </Box>
    </PageShell>
  );
}
