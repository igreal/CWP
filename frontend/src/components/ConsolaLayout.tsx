import { Outlet, NavLink, useLocation } from 'react-router-dom';
import {
  Box,
  Typography,
  IconButton,
  Avatar,
  Menu,
  MenuItem,
} from '@mui/material';
import LogoutIcon from '@mui/icons-material/Logout';
import MenuOpenIcon from '@mui/icons-material/MenuOpen';
import MenuIcon from '@mui/icons-material/Menu';
import { Tooltip } from '@mui/material';
import { useEffect, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { brandAssets, colors, spacing, typography, typeScale } from '../theme/designTokens';
import { getVisibleNav } from '../constants/nav';
import { CorporateBadge } from './ui/CorporateBadge';
import { PendingActionsBell } from './PendingActionsBell';
import { CwpLogo } from './CwpLogo';
import { Sonny } from './sonny/Sonny';
import { ThemeMenuButton } from './ThemeMenuButton';
import { useWorkspace } from '../contexts/WorkspaceContext';
import { ContextSwitcher, DepartmentBand, WorkspaceBrand } from './workspace/Workspace';

const IS_DEMO = import.meta.env.VITE_DEMO_MODE === 'true';

export function ConsolaLayout() {
  const { user, logout, canViewTab } = useAuth();
  const { isCompanyAdmin } = useWorkspace();
  const location = useLocation();
  // La versión real la da el backend (/health → VERSION del build); el env es solo reserva.
  const [appVersion, setAppVersion] = useState<string>(import.meta.env.VITE_APP_VERSION ?? '6.0');
  useEffect(() => {
    fetch('/health')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d?.version && setAppVersion(d.version))
      .catch(() => undefined);
  }, []);
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      const v = localStorage.getItem(SIDEBAR_KEY);
      if (v === '1' || v === '0') return v === '1';
    } catch {
      // sin almacenamiento
    }
    return typeof window !== 'undefined' && window.innerWidth < 900;
  });
  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_KEY, collapsed ? '1' : '0');
    } catch {
      // sin almacenamiento
    }
  }, [collapsed]);
  const visibleNav = getVisibleNav(canViewTab, {
    operator: Boolean(user?.is_platform_operator),
    companyAdmin: isCompanyAdmin,
  });

  const initials = user?.display_name
    ?.split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const currentSection = visibleNav
    .flatMap((g) => g.items)
    .find((item) => location.pathname.startsWith(item.path));

  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: `${collapsed ? RAIL_WIDTH : spacing.sidebarWidth}px 1fr`,
        transition: 'grid-template-columns 160ms ease-out',
        bgcolor: colors.background.default,
        height: '100vh',
        overflow: 'hidden',
      }}
    >
      <Box
        component="aside"
        sx={{
          bgcolor: colors.sidebar.bg,
          color: colors.sidebar.text,
          display: 'flex',
          flexDirection: 'column',
          overflowY: 'auto',
          overflowX: 'hidden',
          borderRight: `1px solid ${colors.sidebar.border}`,
        }}
      >
        {collapsed ? (
          <Box sx={{ pt: 8, pb: 6, display: 'flex', justifyContent: 'center' }}>
            <SidebarSonny size={30} />
          </Box>
        ) : (
          <Box sx={{ px: 6, pt: 8, pb: 10, display: 'flex', flexDirection: 'column', gap: 3 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              <CwpLogo height={26} />
              <SidebarSonny size={30} />
            </Box>
            {brandAssets.productLongName && (
              <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
                {brandAssets.productLongName}
              </Typography>
            )}
          </Box>
        )}

        <WorkspaceBrand collapsed={collapsed} />

        {collapsed ? (
          <Box component="nav" aria-label="Navegación principal" sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 1 }}>
            {visibleNav.map((group, gi) => (
              <Box key={group.section} sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5, pt: gi ? 2 : 0, borderTop: gi ? `1px solid ${colors.sidebar.border}` : 'none', width: 40 }}>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Tooltip key={item.id} title={item.label} placement="right">
                      <Box
                        component={NavLink}
                        to={item.path}
                        aria-label={item.label}
                        sx={{
                          width: 40,
                          height: 40,
                          display: 'grid',
                          placeItems: 'center',
                          borderRadius: '10px',
                          color: colors.sidebar.textMuted,
                          '&:hover': { color: colors.sidebar.text, bgcolor: colors.sidebar.hoverBg },
                          '&.active': { color: colors.sidebar.text, bgcolor: colors.sidebar.hoverBg, boxShadow: `inset 2px 0 0 ${colors.sidebar.activeAccent}` },
                        }}
                      >
                        <Icon fontSize="small" />
                      </Box>
                    </Tooltip>
                  );
                })}
              </Box>
            ))}
          </Box>
        ) : (
        <Box component="nav" aria-label="Navegación principal" sx={{ display: 'flex', flexDirection: 'column', gap: 7, px: 6 }}>
          {visibleNav.map((group) => (
            <Box key={group.section} sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
              <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>{group.section}</Typography>
              {group.items.map((item) => (
                <Box
                  key={item.id}
                  component={NavLink}
                  to={item.path}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 2,
                    ml: -3,
                    textDecoration: 'none',
                    color: colors.sidebar.textMuted,
                    fontSize: '15px',
                    fontFamily: typography.fontFamily,
                    transition: 'color 120ms ease-out',
                    '&::before': {
                      content: '""',
                      width: 4,
                      height: 4,
                      borderRadius: '50%',
                      bgcolor: 'transparent',
                      flexShrink: 0,
                    },
                    '&.active': { color: colors.sidebar.text },
                    '&.active::before': { bgcolor: colors.sidebar.activeAccent },
                    '&:hover': { color: colors.sidebar.text },
                  }}
                >
                  {item.label}
                </Box>
              ))}
            </Box>
          ))}
        </Box>
        )}

        <Box sx={{ mt: 'auto', px: 6, py: 8, display: collapsed ? 'none' : 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            {(user?.display_name || '—').toUpperCase()} · {(user?.role_name || '—').toUpperCase()}
          </Typography>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            V{appVersion} · {IS_DEMO ? 'DEMO' : 'ON-PREM'}
          </Typography>
        </Box>
      </Box>

      <Box sx={{ display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
        <Box
          component="header"
          sx={{
            height: spacing.headerHeight,
            bgcolor: colors.background.default,
            borderBottom: `1px solid ${colors.border.subtle}`,
            display: 'flex',
            alignItems: 'center',
            px: { xs: 3, md: 12 },
            gap: 3,
            flexShrink: 0,
          }}
        >
          <Tooltip title={collapsed ? 'Mostrar menú' : 'Ocultar menú'}>
            <IconButton
              size="small"
              onClick={() => setCollapsed((c) => !c)}
              aria-label={collapsed ? 'Mostrar menú lateral' : 'Ocultar menú lateral'}
              aria-expanded={!collapsed}
            >
              {collapsed ? <MenuIcon fontSize="small" /> : <MenuOpenIcon fontSize="small" />}
            </IconButton>
          </Tooltip>
          <Typography sx={{ ...monoLabelSx, color: colors.text.disabled }}>
            CONSOLA
            {currentSection ? (
              <Box component="span" sx={{ color: colors.text.primary }}>
                {' / '}
                {currentSection.label.toUpperCase()}
              </Box>
            ) : null}
          </Typography>
          <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 1 }}>
            <ContextSwitcher />
            <ThemeMenuButton />
            {canViewTab('inbox') && <PendingActionsBell />}
            <CorporateBadge variant="role" label={user?.role_name || (user?.is_platform_operator ? 'superadmin' : '—')} showIcon={false} shadow={false} />
            <IconButton onClick={(e) => setAnchor(e.currentTarget)} size="small" aria-label="Menú de usuario">
              <Avatar sx={{ width: 34, height: 34, bgcolor: colors.primary.main, color: colors.primary.contrastText, fontFamily: typography.fontFamilyMono, fontSize: typeScale.caption }}>{initials}</Avatar>
            </IconButton>
            <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)}>
              <MenuItem disabled sx={{ opacity: 1 }}>
                <Box>
                  <Typography variant="body2" fontWeight={600}>
                    {user?.display_name}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {user?.email}
                  </Typography>
                </Box>
              </MenuItem>
              <MenuItem
                onClick={() => {
                  setAnchor(null);
                  logout();
                }}
              >
                <LogoutIcon fontSize="small" sx={{ mr: 1 }} />
                Cerrar sesión
              </MenuItem>
            </Menu>
          </Box>
        </Box>
        <DepartmentBand />
        <Box
          component="main"
          sx={{
            flex: 1,
            overflow: 'auto',
            bgcolor: colors.background.default,
            display: 'flex',
            flexDirection: 'column',
            minHeight: 0,
          }}
        >
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}

const SIDEBAR_KEY = 'cwp_sidebar_collapsed';
const RAIL_WIDTH = 64;

/** Etiqueta terciaria: Space Mono, mayúsculas, tracking amplio. */
const monoLabelSx = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.1em',
  lineHeight: 1.4,
  textTransform: 'uppercase' as const,
};

/** Sonny de CWP junto al logotipo: parpadea en reposo y sonríe al pasar el ratón. */
function SidebarSonny({ size }: { size: number }) {
  const [hover, setHover] = useState(false);
  return (
    <Box onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} sx={{ lineHeight: 0 }}>
      <Sonny mood={hover ? 'hecho' : 'disponible'} size={size} color={colors.logo.main} />
    </Box>
  );
}
