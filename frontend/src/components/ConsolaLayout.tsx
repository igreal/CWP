import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Avatar,
  Box,
  Collapse,
  Drawer,
  IconButton,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
  useMediaQuery,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import LogoutIcon from '@mui/icons-material/Logout';
import MenuOpenIcon from '@mui/icons-material/MenuOpen';
import MenuIcon from '@mui/icons-material/Menu';
import StarIcon from '@mui/icons-material/Star';
import StarBorderIcon from '@mui/icons-material/StarBorder';
import WidgetsOutlinedIcon from '@mui/icons-material/WidgetsOutlined';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { ChatTabsProvider } from '../contexts/ChatTabsContext';
import { colors, fx, spacing, typography, typeScale } from '../theme/designTokens';
import { getVisibleNav, type NavItem } from '../constants/nav';
import { CorporateBadge } from './ui/CorporateBadge';
import { PendingActionsBell } from './PendingActionsBell';
import { CwpLogo } from './CwpLogo';
import { Sonny } from './sonny/Sonny';
import { ThemeMenuButton } from './ThemeMenuButton';
import { useWorkspace } from '../contexts/WorkspaceContext';
import { ContextSwitcher, DepartmentBand, WorkspaceBrand } from './workspace/Workspace';

const IS_DEMO = import.meta.env.VITE_DEMO_MODE === 'true';
const SIDEBAR_KEY = 'cwp_sidebar_collapsed';
const NAV_SECTIONS_KEY = 'cwp_nav_sections_collapsed';
const RAIL_WIDTH = 64;
const BOTTOM_NAV_H = 58;
/** Por debajo de 900 px: topbar + navegación inferior. */
const MOBILE_QUERY = '(max-width:899.95px)';
/** Cuántas secciones fijas caben en la barra inferior antes de «Menú». */
const MOBILE_PRIMARY_COUNT = 4;

type NavGroup = { section: string; items: readonly NavItem[] };

export function ConsolaLayout() {
  const { user, logout, canViewTab } = useAuth();
  const { isCompanyAdmin } = useWorkspace();
  const location = useLocation();
  const isMobile = useMediaQuery(MOBILE_QUERY);
  // La versión real la da el backend (/health → VERSION del build); el env es solo reserva.
  const [appVersion, setAppVersion] = useState<string>(import.meta.env.VITE_APP_VERSION ?? '6.0');
  useEffect(() => {
    fetch('/health')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d?.version && setAppVersion(d.version))
      .catch(() => undefined);
  }, []);
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      const v = localStorage.getItem(SIDEBAR_KEY);
      if (v === '1' || v === '0') return v === '1';
    } catch {
      // sin almacenamiento
    }
    return typeof window !== 'undefined' && window.innerWidth < 1280;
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
  // Grupos del menú plegados (localStorage; la sección activa siempre se abre).
  const [closedSections, setClosedSections] = useState<string[]>(() => {
    try {
      const v = JSON.parse(localStorage.getItem(NAV_SECTIONS_KEY) || '[]');
      return Array.isArray(v) ? v : [];
    } catch {
      return [];
    }
  });
  const toggleSection = (section: string) => {
    setClosedSections((prev) => {
      const next = prev.includes(section) ? prev.filter((s) => s !== section) : [...prev, section];
      try {
        localStorage.setItem(NAV_SECTIONS_KEY, JSON.stringify(next));
      } catch {
        // sin almacenamiento
      }
      return next;
    });
  };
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
    .find((item) => location.pathname.startsWith(item.path))
    ?? (location.pathname.startsWith('/app/chats') ? allItems.find((i) => i.id === 'chats') : undefined);

  const mobilePrimary = allItems.slice(0, MOBILE_PRIMARY_COUNT);
  // Clave de sección: anima la entrada al cambiar de área sin re-montar
  // rutas hermanas (p. ej. /app/chats/x → /app/chats/y no reinicia el chat).
  const sectionKey = location.pathname.split('/')[2] ?? '';

  const header = (
    <Box
      component="header"
      sx={{
        height: spacing.headerHeight,
        bgcolor: colors.background.default,
        borderBottom: `1px solid ${colors.border.subtle}`,
        display: 'flex',
        alignItems: 'center',
        px: { xs: 2, md: 12 },
        gap: { xs: 1.5, md: 3 },
        flexShrink: 0,
      }}
    >
      {isMobile ? (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, minWidth: 0 }}>
          <SidebarSonny size={28} />
          <Typography sx={{ ...monoLabelSx, color: colors.text.disabled, display: { xs: 'none', sm: 'block' } }}>
            {currentSection ? currentSection.label.toUpperCase() : 'CONSOLA'}
          </Typography>
        </Box>
      ) : (
        <>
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
        </>
      )}
      <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 1 }}>
        <ContextSwitcher />
        <ThemeMenuButton />
        {canViewTab('inbox') && <PendingActionsBell />}
        {!isMobile && (
          <CorporateBadge variant="role" label={user?.role_name || (user?.is_platform_operator ? 'superadmin' : '—')} showIcon={false} shadow={false} />
        )}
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
  );

  const mainArea = (
    <Box sx={{ display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0, flex: 1 }}>
      {header}
      <DepartmentBand />
      <Box
        component="main"
        key={sectionKey}
        className="cwp-page-enter"
        sx={{
          flex: 1,
          overflow: 'auto',
          bgcolor: colors.background.default,
          display: 'flex',
          flexDirection: 'column',
          minHeight: 0,
          // Retícula de puntos apenas visible: textura «instrumento».
          backgroundImage: fx.dotGridImage,
          backgroundSize: `${fx.dotGridSize}px ${fx.dotGridSize}px`,
          pb: isMobile ? `${BOTTOM_NAV_H + 8}px` : 0,
        }}
      >
        <Outlet />
      </Box>
    </Box>
  );

  return (
    <ChatTabsProvider>
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: isMobile ? '1fr' : `${collapsed ? RAIL_WIDTH : spacing.sidebarWidth}px 1fr`,
          transition: `grid-template-columns 240ms ${fx.ease}`,
          bgcolor: colors.background.default,
          height: '100dvh',
          overflow: 'hidden',
        }}
      >
        {!isMobile && (
          <Sidebar
            collapsed={collapsed}
            orderedNav={orderedNav}
            favItems={favItems}
            navFavs={navFavs}
            onToggleFav={toggleFav}
            onDragStart={(id) => { dragId.current = id; }}
            onDropItem={onDropItem}
            closedSections={closedSections}
            onToggleSection={toggleSection}
            appVersion={appVersion}
            userLabel={`${(user?.display_name || '—').toUpperCase()} · ${(user?.role_name || '—').toUpperCase()}`}
            envLabel={IS_DEMO ? 'DEMO' : 'ON-PREM'}
          />
        )}
        {mainArea}

        {/* Navegación inferior (móvil) */}
        {isMobile && (
          <BottomNav
            items={mobilePrimary}
            onOpenMenu={() => setMobileNavOpen(true)}
            pathname={location.pathname}
          />
        )}
        <Drawer
          anchor="left"
          open={isMobile && mobileNavOpen}
          onClose={() => setMobileNavOpen(false)}
          PaperProps={{ sx: { width: 300, bgcolor: colors.sidebar.bg, color: colors.sidebar.text } }}
        >
          <Box sx={{ px: 5, pt: 5, pb: 3, display: 'flex', alignItems: 'center', gap: 2 }}>
            <CwpLogo height={24} />
            <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>v{appVersion}</Typography>
          </Box>
          <Box sx={{ pb: 4, overflowY: 'auto' }}>
            <NavSections
              groups={orderedNav}
              favItems={favItems}
              navFavs={navFavs}
              onToggleFav={toggleFav}
              onDragStart={(id) => { dragId.current = id; }}
              onDropItem={onDropItem}
              onNavigate={() => setMobileNavOpen(false)}
              closedSections={closedSections}
              onToggleSection={toggleSection}
            />
          </Box>
        </Drawer>
      </Box>
    </ChatTabsProvider>
  );
}

/* ── Sidebar (desktop / tablet) ── */

function Sidebar({
  collapsed,
  orderedNav,
  favItems,
  navFavs,
  onToggleFav,
  onDragStart,
  onDropItem,
  closedSections,
  onToggleSection,
  appVersion,
  userLabel,
  envLabel,
}: {
  collapsed: boolean;
  orderedNav: NavGroup[];
  favItems: readonly NavItem[];
  navFavs: string[];
  onToggleFav: (id: string) => void;
  onDragStart: (id: string) => void;
  onDropItem: (id: string) => void;
  closedSections: string[];
  onToggleSection: (section: string) => void;
  appVersion: string;
  userLabel: string;
  envLabel: string;
}) {
  return (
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
          {orderedNav.map((group, gi) => (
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
                        transition: `color ${fx.duration.fast}ms ease-out, background-color ${fx.duration.fast}ms ease-out`,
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
        <NavSections
          groups={orderedNav}
          favItems={favItems}
          navFavs={navFavs}
          onToggleFav={onToggleFav}
          onDragStart={onDragStart}
          onDropItem={onDropItem}
          closedSections={closedSections}
          onToggleSection={onToggleSection}
        />
      )}

      <Box sx={{ mt: 'auto', px: 6, py: 8, display: collapsed ? 'none' : 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
          {userLabel}
        </Typography>
        <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
          {envLabel}
        </Typography>
      </Box>
    </Box>
  );
}

/* ── Secciones de navegación expandidas (sidebar y drawer móvil) ── */

function NavSections({
  groups,
  favItems,
  navFavs,
  onToggleFav,
  onDragStart,
  onDropItem,
  onNavigate,
  closedSections = [],
  onToggleSection,
}: {
  groups: NavGroup[];
  favItems: readonly NavItem[];
  navFavs: string[];
  onToggleFav: (id: string) => void;
  onDragStart: (id: string) => void;
  onDropItem: (id: string) => void;
  onNavigate?: () => void;
  closedSections?: string[];
  onToggleSection?: (section: string) => void;
}) {
  const location = useLocation();
  return (
    <Box component="nav" aria-label="Navegación principal" sx={{ display: 'flex', flexDirection: 'column', gap: 7, px: 6 }}>
      {favItems.length > 0 && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>FAVORITOS</Typography>
          {favItems.map((item) => (
            <Box
              key={`fav-${item.id}`}
              component={NavLink}
              to={item.path}
              onClick={onNavigate}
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
      {groups.map((group) => {
        const hasActive = group.items.some((i) => location.pathname.startsWith(i.path));
        const open = hasActive || !closedSections.includes(group.section);
        return (
          <Box key={group.section} sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            <Box
              component="button"
              type="button"
              onClick={() => onToggleSection?.(group.section)}
              aria-expanded={open}
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 1,
                p: 0,
                border: 'none',
                bgcolor: 'transparent',
                cursor: 'pointer',
                textAlign: 'left',
                '&:hover .nav-section-label': { color: colors.sidebar.textMuted },
                '&:hover .nav-section-chevron': { color: colors.sidebar.textMuted },
              }}
            >
              <Typography className="nav-section-label" sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled, transition: `color ${fx.duration.fast}ms ease-out` }}>
                {group.section}
              </Typography>
              <ExpandMoreIcon
                className="nav-section-chevron"
                sx={{
                  fontSize: 15,
                  color: colors.sidebar.textDisabled,
                  transform: open ? 'rotate(0deg)' : 'rotate(-90deg)',
                  transition: `transform ${fx.duration.base}ms ${fx.ease}, color ${fx.duration.fast}ms ease-out`,
                }}
              />
            </Box>
            <Collapse in={open} timeout={200}>
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                {group.items.map((item) => {
                  const fav = navFavs.includes(item.id);
                  const Icon = item.icon;
                  return (
                    <Box
                      key={item.id}
                      draggable={!onNavigate}
                      onDragStart={() => onDragStart(item.id)}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={() => onDropItem(item.id)}
                      sx={{ display: 'flex', alignItems: 'center', gap: 1, ml: -3 }}
                    >
                      <Box
                        component={NavLink}
                        to={item.path}
                        onClick={onNavigate}
                        sx={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 2,
                          flex: 1,
                          textDecoration: 'none',
                          color: colors.sidebar.textMuted,
                          fontSize: '15px',
                          fontFamily: typography.fontFamily,
                          transition: `color ${fx.duration.fast}ms ease-out`,
                          '&::before': {
                            content: '""',
                            width: 4,
                            height: 4,
                            borderRadius: '50%',
                            bgcolor: 'transparent',
                            flexShrink: 0,
                            transition: `background-color ${fx.duration.fast}ms ease-out, box-shadow ${fx.duration.base}ms ease-out`,
                          },
                          '&.active': { color: colors.sidebar.text },
                          '&.active::before': { bgcolor: colors.sidebar.activeAccent, boxShadow: `0 0 8px ${colors.sidebar.activeAccent}` },
                          '&.active .nav-item-ico': { color: colors.sidebar.activeAccent },
                          '&:hover': { color: colors.sidebar.text },
                        }}
                      >
                        <Box className="nav-item-ico" sx={{ width: 18, display: 'flex', justifyContent: 'center', flexShrink: 0, color: 'inherit', transition: `color ${fx.duration.fast}ms ease-out` }}>
                          <Icon sx={{ fontSize: 15 }} />
                        </Box>
                        {item.label}
                      </Box>
                      <IconButton
                        size="small"
                        aria-label={fav ? 'Quitar de favoritos' : 'Añadir a favoritos'}
                        onClick={(e) => { e.preventDefault(); onToggleFav(item.id); }}
                        sx={{ p: 0.25, opacity: fav ? 1 : 0.25, color: colors.sidebar.activeAccent,
                              '&:hover': { opacity: 1, bgcolor: 'transparent' } }}
                      >
                        {fav ? <StarIcon sx={{ fontSize: 14 }} /> : <StarBorderIcon sx={{ fontSize: 14 }} />}
                      </IconButton>
                    </Box>
                  );
                })}
              </Box>
            </Collapse>
          </Box>
        );
      })}
    </Box>
  );
}

/* ── Navegación inferior móvil ── */

function BottomNav({
  items,
  onOpenMenu,
  pathname,
}: {
  items: readonly NavItem[];
  onOpenMenu: () => void;
  pathname: string;
}) {
  const navigate = useNavigate();
  return (
    <Box
      component="nav"
      aria-label="Navegación inferior"
      sx={{
        position: 'fixed',
        left: 0,
        right: 0,
        bottom: 0,
        height: BOTTOM_NAV_H,
        zIndex: 1100,
        display: 'flex',
        alignItems: 'stretch',
        bgcolor: colors.sidebar.bg,
        borderTop: `1px solid ${colors.sidebar.border}`,
        paddingBottom: 'env(safe-area-inset-bottom)',
        backdropFilter: 'blur(12px)',
      }}
    >
      {items.map((item) => {
        const Icon = item.icon;
        const active = pathname === item.path || pathname.startsWith(`${item.path}/`) || (item.id === 'chats' && pathname.startsWith('/app/inbox/chats'));
        return (
          <Box
            key={item.id}
            component="button"
            type="button"
            onClick={() => navigate(item.path)}
            aria-label={item.label}
            aria-current={active ? 'page' : undefined}
            sx={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 0.25,
              border: 'none',
              bgcolor: 'transparent',
              cursor: 'pointer',
              color: active ? colors.sidebar.text : colors.sidebar.textDisabled,
              boxShadow: active ? `inset 0 2px 0 ${colors.sidebar.activeAccent}` : 'none',
              transition: `color ${fx.duration.fast}ms ease-out`,
              font: 'inherit',
              position: 'relative',
            }}
          >
            <Icon sx={{ fontSize: 21 }} />
            <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '9px', letterSpacing: '0.08em', textTransform: 'uppercase' }}>
              {item.label}
            </Typography>
          </Box>
        );
      })}
      <Box
        component="button"
        type="button"
        onClick={onOpenMenu}
        aria-label="Abrir menú completo"
        sx={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 0.25,
          border: 'none',
          bgcolor: 'transparent',
          cursor: 'pointer',
          color: colors.sidebar.textDisabled,
          font: 'inherit',
        }}
      >
        <WidgetsOutlinedIcon sx={{ fontSize: 21 }} />
        <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '9px', letterSpacing: '0.08em', textTransform: 'uppercase' }}>
          Menú
        </Typography>
      </Box>
    </Box>
  );
}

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
