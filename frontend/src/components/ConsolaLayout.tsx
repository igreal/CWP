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
        <Box sx={{ p: 2.2, pb: 1.5, borderBottom: `1px solid ${colors.sidebar.border}` }}>
          <Box component="img" src={logoPaths.horizontal} alt="Aliseda" sx={{ height: 32, width: 'auto', display: 'block' }} />
          <Typography sx={{ fontSize: typography.fontSize.caption, color: colors.sidebar.textMuted, mt: 1, lineHeight: 1.4 }}>
            {brandAssets.productName} · Plataforma de agentes · v{APP_VERSION}
          </Typography>
        </Box>

        {visibleNav.map((group) => (
          <Box key={group.section} sx={{ px: 1.2, pt: 1.5 }}>
            <Typography
              sx={{
                fontSize: typography.fontSize.eyebrow,
                letterSpacing: pageEyebrowSpacing,
                textTransform: 'uppercase',
                color: colors.sidebar.textMuted,
                px: 1.2,
                pb: 0.6,
                fontWeight: typography.fontWeight.semibold,
                fontFamily: typography.fontFamilyDisplay,
              }}
            >
              {group.section}
            </Typography>
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <Box
                  key={item.id}
                  component={NavLink}
                  to={item.path}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 1.2,
                    px: 1.4,
                    py: 1,
                    borderRadius: `${shapeRadiusSm}px`,
                    mb: 0.2,
                    textDecoration: 'none',
                    color: colors.sidebar.text,
                    fontSize: typography.fontSize.body,
                    fontWeight: typography.fontWeight.medium,
                    fontFamily: typography.fontFamilyDisplay,
                    '&.active': {
                      bgcolor: colors.sidebar.activeBg,
                      color: colors.primary.main,
                      boxShadow: `inset 3px 0 0 ${colors.sidebar.activeAccent}`,
                    },
                    '&:hover': { bgcolor: colors.sidebar.hoverBg },
                    '& .MuiSvgIcon-root': { fontSize: 18, opacity: 0.88 },
                  }}
                >
                  <Icon fontSize="small" />
                  {item.label}
                </Box>
              );
            })}
          </Box>
        ))}

        <Box
          sx={{
            mt: 'auto',
            p: 2,
            fontSize: typography.fontSize.caption,
            color: colors.sidebar.textDisabled,
            borderTop: `1px solid ${colors.sidebar.border}`,
            lineHeight: 1.45,
          }}
        >
          {IS_DEMO ? 'Entorno demo' : 'Entorno de desarrollo'}
          <br />
          {brandAssets.companyName}
        </Box>
      </Box>

      <Box sx={{ display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
        <Box
          component="header"
          sx={{
            height: spacing.headerHeight,
            bgcolor: colors.background.paper,
            borderBottom: `1px solid ${colors.border.subtle}`,
            display: 'flex',
            alignItems: 'center',
            px: 3,
            gap: 1.5,
            flexShrink: 0,
          }}
        >
          <Typography variant="body2" color="text.secondary" sx={{ fontFamily: typography.fontFamilyDisplay }}>
            Consola
            {currentSection ? (
              <>
                {' / '}
                <Typography component="span" variant="body2" color="text.primary" fontWeight={600}>
                  {currentSection.label}
                </Typography>
              </>
            ) : null}
          </Typography>
          <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 1 }}>
            {canViewTab('inbox') && <PendingActionsBell />}
            <CorporateBadge variant="role" label={user?.role_name || '—'} showIcon={false} shadow={false} />
            <IconButton onClick={(e) => setAnchor(e.currentTarget)} size="small" aria-label="Menú de usuario">
              <Avatar sx={{ width: 34, height: 34, bgcolor: colors.primary.main, fontSize: typeScale.body }}>{initials}</Avatar>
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

const pageEyebrowSpacing = '0.12em';
const shapeRadiusSm = 8;
