import type { SvgIconComponent } from '@mui/icons-material';
import InboxIcon from '@mui/icons-material/Inbox';
import DashboardIcon from '@mui/icons-material/Dashboard';
import ManageSearchIcon from '@mui/icons-material/ManageSearch';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import BoltIcon from '@mui/icons-material/Bolt';
import HubIcon from '@mui/icons-material/Hub';
import MenuBookIcon from '@mui/icons-material/MenuBook';
import GroupIcon from '@mui/icons-material/Group';
import SettingsIcon from '@mui/icons-material/Settings';
export { colors, spacing, typography, cwpTokens } from '../theme/designTokens';

export const CWP_NAV = [
  { section: 'Mi trabajo', items: [{ id: 'inbox', label: 'Mi inbox', path: '/app/inbox', icon: InboxIcon }] },
  {
    section: 'Supervisión',
    items: [
      { id: 'dashboard', label: 'Centro de mando', path: '/app/dashboard', icon: DashboardIcon },
      { id: 'auditoria', label: 'Auditoría', path: '/app/auditoria', icon: ManageSearchIcon },
    ],
  },
  {
    section: 'Plataforma',
    items: [
      { id: 'agentes', label: 'Agentes', path: '/app/agentes', icon: SmartToyIcon },
      { id: 'capacidades', label: 'Skills', path: '/app/capacidades', icon: BoltIcon },
      { id: 'mcps', label: 'Conectores MCP', path: '/app/mcps', icon: HubIcon },
      { id: 'conocimiento', label: 'Conocimiento', path: '/app/conocimiento', icon: MenuBookIcon },
    ],
  },
  {
    section: 'Sistema',
    items: [
      { id: 'usuarios', label: 'Usuarios y roles', path: '/app/usuarios', icon: GroupIcon },
      { id: 'config', label: 'Ajustes', path: '/app/config', icon: SettingsIcon },
    ],
  },
] as const;

export type CWPTabId = (typeof CWP_NAV)[number]['items'][number]['id'];

export type NavItem = {
  id: CWPTabId;
  label: string;
  path: string;
  icon: SvgIconComponent;
};

export function getVisibleNav(canViewTab: (id: CWPTabId) => boolean) {
  return CWP_NAV.map((group) => ({
    ...group,
    items: group.items.filter((item) => canViewTab(item.id)),
  })).filter((group) => group.items.length > 0);
}
