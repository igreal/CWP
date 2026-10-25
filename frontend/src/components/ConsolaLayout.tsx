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
import StarIcon from '@mui/icons-material/Star';
import StarBorderIcon from '@mui/icons-material/StarBorder';
import { Tooltip } from '@mui/material';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { colors, spacing, typography, typeScale } from '../theme/designTokens';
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

  // Preferencias de menú por usuario (BD): favoritos + orden + colapsado.
  const [navFavs, setNavFavs] = useState<string[]>([]);
  const [navOrder, setNavOrder] = useState<string[]>([]);
  const navLoaded = useRef(false);
  const dragId = useRef<string | null>(null);
  useEffect(() => {
    fetch('/api/access/me/preferencias')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d) return;
        if (Array.isArray(d.nav_favorites)) setNavFavs(d.nav_favorites);
        if (Array.isArray(d.nav_order)) setNavOrder(d.nav_order);
        if (d.sidebar_collapsed !== null && d.sidebar_collapsed !== undefined) {
          setCollapsed(Boolean(d.sidebar_collapsed));
        }
        navLoaded.current = true;
      })
      .catch(() => { navLoaded.current = true; });
  }, []);
  const savePrefs = (favs: string[], order: string[], coll: boolean) => {
    if (!navLoaded.current) return;
    fetch('/api/access/me/preferencias', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nav_favorites: favs, nav_order: order, sidebar_collapsed: coll }),
    }).catch(() => undefined);
  };

  const allItems = useMemo(
    () => visibleNav.flatMap((g) => g.items),
    [visibleNav],
  );
  const favItems = useMemo(
    () => navFavs.map((id) => allItems.find((i) => i.id === id)).filter(Boolean) as typeof allItems,
    [navFavs, allItems],
  );
  const toggleFav = (id: string) => {
    const next = navFavs.includes(id) ? navFavs.filter((f) => f !== id) : [...navFavs, id];
    setNavFavs(next);
    savePrefs(next, navOrder, collapsed);
  };

  // Orden personalizado: aplica nav_order dentro de cada sección visible.
  const orderedNav = useMemo(() => {
    if (!navOrder.length) return visibleNav;
    return visibleNav.map((g) => ({
      ...g,
      items: [...g.items].sort((a, b) => {
        const ia = navOrder.indexOf(a.id);
        const ib = navOrder.indexOf(b.id);
        if (ia === -1 && ib === -1) return 0;
        if (ia === -1) return 1;
        if (ib === -1) return -1;
        return ia - ib;
      }),
    }));
  }, [visibleNav, navOrder]);

  const onDropItem = (targetId: string) => {
    const from = dragId.current;
    dragId.current = null;
    if (!from || from === targetId) return;
    const ids: string[] = orderedNav.flatMap((g) => g.items).map((i) => String(i.id));
    const next = ids.filter((i) => i !== from);
    next.splice(next.indexOf(targetId) + 1, 0, from);
    setNavOrder(next);
    savePrefs(navFavs, next, collapsed);
  };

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
            <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
              v{appVersion}
            </Typography>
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
          {favItems.length > 0 && (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
              <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>FAVORITOS</Typography>
              {favItems.map((item) => (
                <Box
                  key={`fav-${item.id}`}
                  component={NavLink}
                  to={item.path}
                  sx={{
                    display: 'flex', alignItems: 'center', gap: 2, ml: -3, textDecoration: 'none',
                    color: colors.sidebar.textMuted, fontSize: '15px', fontFamily: typography.fontFamily,
                    '&.active': { color: colors.sidebar.text },
                    '&:hover': { color: colors.sidebar.text },
                  }}
                >
                  <StarIcon sx={{ fontSize: 13, color: colors.sidebar.activeAccent }} />
                  {item.label}
                </Box>
              ))}
            </Box>
          )}
          {orderedNav.map((group) => (
            <Box key={group.section} sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
              <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>{group.section}</Typography>
              {group.items.map((item) => {
                const fav = navFavs.includes(item.id);
                return (
                <Box
                  key={item.id}
                  draggable
                  onDragStart={() => { dragId.current = item.id; }}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => onDropItem(item.id)}
                  sx={{ display: 'flex', alignItems: 'center', gap: 1, ml: -3 }}
                >
                  <Box
                    component={NavLink}
                    to={item.path}
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 2,
                      flex: 1,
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
                  <IconButton
                    size="small"
                    aria-label={fav ? 'Quitar de favoritos' : 'Añadir a favoritos'}
                    onClick={(e) => { e.preventDefault(); toggleFav(item.id); }}
                    sx={{ p: 0.25, opacity: fav ? 1 : 0.25, color: colors.sidebar.activeAccent,
                          '&:hover': { opacity: 1, bgcolor: 'transparent' } }}
                  >
                    {fav ? <StarIcon sx={{ fontSize: 14 }} /> : <StarBorderIcon sx={{ fontSize: 14 }} />}
                  </IconButton>
                </Box>
                );
              })}
            </Box>
          ))}
        </Box>
        )}

        <Box sx={{ mt: 'auto', px: 6, py: 8, display: collapsed ? 'none' : 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            {(user?.display_name || '—').toUpperCase()} · {(user?.role_name || '—').toUpperCase()}
          </Typography>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            {IS_DEMO ? 'DEMO' : 'ON-PREM'}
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
              onClick={() => { const n = !collapsed; setCollapsed(n); savePrefs(navFavs, navOrder, n); }}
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
