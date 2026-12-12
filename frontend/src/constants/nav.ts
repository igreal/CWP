import type { SvgIconComponent } from '@mui/icons-material';
import InboxIcon from '@mui/icons-material/Inbox';
import AppsIcon from '@mui/icons-material/Apps';
import DashboardIcon from '@mui/icons-material/Dashboard';
import ManageSearchIcon from '@mui/icons-material/ManageSearch';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import BoltIcon from '@mui/icons-material/Bolt';
import HubIcon from '@mui/icons-material/Hub';
import MenuBookIcon from '@mui/icons-material/MenuBook';
import GroupIcon from '@mui/icons-material/Group';
import SettingsIcon from '@mui/icons-material/Settings';
import AccountTreeIcon from '@mui/icons-material/AccountTree';
import AltRouteIcon from '@mui/icons-material/AltRoute';
import BusinessIcon from '@mui/icons-material/Business';
import PublicIcon from '@mui/icons-material/Public';
import ScheduleIcon from '@mui/icons-material/Schedule';
import FolderSharedIcon from '@mui/icons-material/FolderShared';
import TravelExploreIcon from '@mui/icons-material/TravelExplore';
import AutoFixHighIcon from '@mui/icons-material/AutoFixHigh';
import ForumIcon from '@mui/icons-material/Forum';
import ForumOutlinedIcon from '@mui/icons-material/ForumOutlined';
import ApartmentIcon from '@mui/icons-material/Apartment';
import ScatterPlotIcon from '@mui/icons-material/ScatterPlot';
import DescriptionIcon from '@mui/icons-material/Description';
import GroupsIcon from '@mui/icons-material/Groups';
import ConfirmationNumberIcon from '@mui/icons-material/ConfirmationNumber';
export { colors, spacing, typography, cwpTokens } from '../theme/designTokens';

export const CWP_NAV = [
  {
    section: 'Mi trabajo',
    items: [
      { id: 'inbox', label: 'Mi inbox', path: '/app/inbox', icon: InboxIcon },
      { id: 'chats', label: 'Chats', path: '/app/chats', icon: ForumOutlinedIcon },
      { id: 'salas', label: 'Salas', path: '/app/salas', icon: GroupsIcon },
      { id: 'apps', label: 'Apps del departamento', path: '/app/apps', icon: AppsIcon },
      { id: 'mensajeria', label: 'Mensajería', path: '/app/mensajeria', icon: ForumIcon },
      { id: 'expedientes', label: 'Expedientes', path: '/app/expedientes', icon: FolderSharedIcon },
      { id: 'tickets', label: 'Tickets', path: '/app/tickets', icon: ConfirmationNumberIcon },
      { id: 'constelacion', label: 'Constelación', path: '/app/constelacion', icon: ScatterPlotIcon },
      { id: 'documentos', label: 'Mis documentos', path: '/app/documentos', icon: DescriptionIcon },
    ],
  },
  {
    section: 'Organización',
    items: [
      { id: 'organigrama', label: 'Organigrama', path: '/app/organigrama', icon: AccountTreeIcon },
      { id: 'procesos', label: 'Procesos', path: '/app/procesos', icon: AltRouteIcon },
    ],
  },
  {
    section: 'Transformación',
    items: [
      { id: 'descubrimiento', label: 'Descubrimiento', path: '/app/descubrimiento', icon: TravelExploreIcon },
      { id: 'transformacion', label: 'Propuestas', path: '/app/transformacion', icon: AutoFixHighIcon },
    ],
  },
  {
    section: 'Supervisión',
    items: [
      { id: 'dashboard', label: 'Centro de mando', path: '/app/dashboard', icon: DashboardIcon },
      { id: 'ciclo-vida', label: 'Ciclo de vida', path: '/app/ciclo-vida', icon: AccountTreeIcon },
      { id: 'auditoria', label: 'Auditoría', path: '/app/auditoria', icon: ManageSearchIcon },
      { id: 'programadas', label: 'Tareas programadas', path: '/app/programadas', icon: ScheduleIcon },
    ],
  },
  {
    section: 'Plataforma',
    items: [
      { id: 'generador', label: 'Generador', path: '/app/generador', icon: AutoFixHighIcon },
      { id: 'agentes', label: 'Agentes', path: '/app/agentes', icon: SmartToyIcon },
      { id: 'conocimiento', label: 'Conocimiento', path: '/app/conocimiento', icon: MenuBookIcon },
      { id: 'capacidades', label: 'Skills', path: '/app/capacidades', icon: BoltIcon },
      { id: 'mcps', label: 'Herramientas', path: '/app/mcps', icon: HubIcon },
    ],
  },
  {
    section: 'Sistema',
    items: [
      { id: 'usuarios', label: 'Usuarios y roles', path: '/app/usuarios', icon: GroupIcon },
      { id: 'departamentos', label: 'Departamentos y marca', path: '/app/departamentos', icon: ApartmentIcon },
      { id: 'empresa', label: 'Empresa y suscripción', path: '/app/empresa', icon: BusinessIcon },
      { id: 'gobierno', label: 'Gobierno', path: '/app/gobierno', icon: AccountTreeIcon },
      { id: 'config', label: 'Ajustes', path: '/app/config', icon: SettingsIcon },
    ],
  },
  {
    section: 'Operador',
    items: [{ id: 'plataforma', label: 'Plataforma', path: '/app/plataforma', icon: PublicIcon }],
  },
] as const;

export type CWPTabId = (typeof CWP_NAV)[number]['items'][number]['id'];

export type NavItem = {
  id: CWPTabId;
  label: string;
  path: string;
  icon: SvgIconComponent;
};

/** Entradas que no son pestañas con permiso propio: se resuelven aquí. */
const NAV_ALIASES: Partial<Record<CWPTabId, CWPTabId>> = { empresa: 'config', programadas: 'agentes', expedientes: 'inbox', chats: 'inbox', apps: 'inbox', salas: 'inbox' };

export function getVisibleNav(
  canViewTab: (id: CWPTabId) => boolean,
  opts: { operator?: boolean; companyAdmin?: boolean } = {},
) {
  return CWP_NAV.map((group) => ({
    ...group,
    items: group.items.filter((item) =>
      item.id === 'plataforma'
        ? Boolean(opts.operator)
        : item.id === 'departamentos'
          ? Boolean(opts.operator || opts.companyAdmin)
          : canViewTab(NAV_ALIASES[item.id] ?? item.id),
    ),
  })).filter((group) => group.items.length > 0);
}
