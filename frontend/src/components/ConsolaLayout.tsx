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
import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { brandAssets, colors, logoPaths, spacing, typography, typeScale } from '../theme/designTokens';
import { getVisibleNav } from '../constants/nav';
import { CorporateBadge } from './ui/CorporateBadge';
import { PendingActionsBell } from './PendingActionsBell';

const APP_VERSION = import.meta.env.VITE_APP_VERSION ?? '0.2';
const IS_DEMO = import.meta.env.VITE_DEMO_MODE === 'true';

export function ConsolaLayout() {
  const { user, logout, canViewTab } = useAuth();
  const location = useLocation();
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const visibleNav = getVisibleNav(canViewTab);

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
        gridTemplateColumns: `${spacing.sidebarWidth}px 1fr`,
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
          borderRight: `1px solid ${colors.sidebar.border}`,
        }}
      >
        <Box sx={{ px: 6, pt: 8, pb: 10, display: 'flex', flexDirection: 'column', gap: 3 }}>
          <Box component="img" src={logoPaths.horizontal} alt={brandAssets.productName} sx={{ height: 26, width: 'auto', display: 'block', alignSelf: 'flex-start' }} />
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            {brandAssets.productLongName}
          </Typography>
        </Box>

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

        <Box sx={{ mt: 'auto', px: 6, py: 8, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            {(user?.display_name || '—').toUpperCase()} · {(user?.role_name || '—').toUpperCase()}
          </Typography>
          <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>
            V{APP_VERSION} · {IS_DEMO ? 'DEMO' : 'ON-PREM'}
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
            px: 12,
            gap: 3,
            flexShrink: 0,
          }}
        >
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
            {canViewTab('inbox') && <PendingActionsBell />}
            <CorporateBadge variant="role" label={user?.role_name || '—'} showIcon={false} shadow={false} />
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

/** Etiqueta terciaria: Space Mono, mayúsculas, tracking amplio. */
const monoLabelSx = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.1em',
  lineHeight: 1.4,
  textTransform: 'uppercase' as const,
};
