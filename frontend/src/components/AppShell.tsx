import { Box, List, ListItemButton, ListItemText, Typography } from '@mui/material';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { colors } from '../theme/palette';
import { setToken } from '../api/client';

/** Menús por sección y perfil (RF-UX + RF-PERF). */
const NAV = [
  { section: 'Ejecución', profiles: ['admin', 'keyuser', 'user'], items: [
    { to: '/app/inbox', label: 'Mi inbox' },
    { to: '/app/chats', label: 'Chats' },
  ]},
  { section: 'Supervisión', profiles: ['admin', 'keyuser'], items: [
    { to: '/app/dashboard', label: 'Centro de mando' },
    { to: '/app/lifecycle', label: 'Ciclo de vida' },
    { to: '/app/auditoria', label: 'Auditoría' },
  ]},
  { section: 'Diseño', profiles: ['keyuser', 'user'], items: [
    { to: '/app/agentes', label: 'Agentes' },
    { to: '/app/agentes/nuevo', label: 'Generador' },
  ]},
  { section: 'Configuración', profiles: ['admin'], items: [
    { to: '/app/config', label: 'Empresa' },
  ]},
];

export default function AppShell({ profile }: { profile: string }) {
  const nav = useNavigate();
  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <Box component="nav" sx={{
        width: 220, bgcolor: colors.sidebar.bg, color: colors.sidebar.text,
        p: 2, display: 'flex', flexDirection: 'column', flexShrink: 0,
      }}>
        <Typography sx={{ color: colors.accent.main, fontWeight: 800, mb: 3, letterSpacing: 1 }}>
          CWP10
        </Typography>
        {NAV.filter(g => g.profiles.includes(profile)).map(g => (
          <Box key={g.section} sx={{ mb: 2 }}>
            <Typography sx={{ fontSize: 11, color: colors.sidebar.textDim, textTransform: 'uppercase', mb: .5 }}>
              {g.section}
            </Typography>
            <List dense disablePadding>
              {g.items.map(i => (
                <ListItemButton key={i.to} component={NavLink} to={i.to}
                  sx={{
                    borderRadius: 1, py: .4, color: colors.sidebar.text,
                    '&.active': { bgcolor: 'rgba(255,106,0,.15)', color: colors.accent.light },
                  }}>
                  <ListItemText primary={i.label} primaryTypographyProps={{ fontSize: 13 }} />
                </ListItemButton>
              ))}
            </List>
          </Box>
        ))}
        <Box sx={{ mt: 'auto' }}>
          <ListItemButton onClick={() => { setToken(null); nav('/login'); }}
            sx={{ borderRadius: 1, color: colors.sidebar.textDim }}>
            <ListItemText primary="Salir" primaryTypographyProps={{ fontSize: 13 }} />
          </ListItemButton>
        </Box>
      </Box>
      <Box sx={{ flex: 1, p: 3, bgcolor: 'background.default' }}>
        <Outlet />
      </Box>
    </Box>
  );
}
