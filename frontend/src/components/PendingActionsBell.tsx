import { Badge, Box, Divider, IconButton, Menu, MenuItem, Tooltip, Typography } from '@mui/material';
import NotificationsNoneIcon from '@mui/icons-material/NotificationsNone';
import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { bandejaApi, Notice, noticeHref, sinceLabel } from '../services/busApi';
import { colors, typeScale } from '../theme/designTokens';

const POLL_INTERVAL_MS = 30_000;

/** CWP 3.2 · Campana del header: avisos sin leer de la bandeja de Mi inbox. */
export function PendingActionsBell() {
  const [items, setItems] = useState<Notice[]>([]);
  const [unread, setUnread] = useState(0);
  const [pending, setPending] = useState(0);
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const refresh = useCallback(async () => {
    try {
      const r = await bandejaApi.list('sin_leer');
      setItems(r.avisos.slice(0, 8));
      setUnread(r.contadores.sin_leer);
      setPending(r.contadores.accion);
    } catch {
      // Sin permiso de inbox o error transitorio: la campana no muestra nada.
      setItems([]);
      setUnread(0);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, POLL_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [refresh]);

  useEffect(() => {
    refresh();
  }, [location.pathname, refresh]);

  const open = async (n: Notice) => {
    setAnchor(null);
    try {
      await bandejaApi.mark(n.id, { leido: true });
    } catch {
      /* no bloquea la navegación */
    }
    navigate(noticeHref(n.enlace) || '/app/inbox');
  };

  return (
    <>
      <Tooltip title={unread ? `${unread} avisos sin leer${pending ? ` · ${pending} requieren acción` : ''}` : 'Sin avisos nuevos'}>
        <IconButton
          size="small"
          aria-label="Avisos de los agentes"
          onClick={(e) => {
            refresh();
            setAnchor(e.currentTarget);
          }}
        >
          <Badge badgeContent={unread} color={pending ? 'error' : 'primary'} max={9}>
            <NotificationsNoneIcon sx={{ fontSize: 22 }} />
          </Badge>
        </IconButton>
      </Tooltip>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        slotProps={{ paper: { sx: { width: 380, maxHeight: 460 } } }}
      >
        {items.length === 0 && (
          <MenuItem disabled sx={{ opacity: 1 }}>
            <Typography variant="body2" color="text.secondary">
              No tienes avisos sin leer.
            </Typography>
          </MenuItem>
        )}
        {items.map((n) => (
          <MenuItem key={n.id} onClick={() => open(n)} sx={{ alignItems: 'flex-start', gap: 1.2, py: 1.1, whiteSpace: 'normal' }}>
            <Typography sx={{ fontSize: 18, lineHeight: 1.3 }}>{n.icono}</Typography>
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.35 }}>{n.titulo}</Typography>
              <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary }}>
                {n.agente?.nombre || 'Kiril'} · {sinceLabel(n.creado)}
              </Typography>
            </Box>
          </MenuItem>
        ))}
        <Divider />
        <MenuItem
          onClick={() => {
            setAnchor(null);
            navigate('/app/inbox');
          }}
        >
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            Abrir la bandeja de Mi inbox
          </Typography>
        </MenuItem>
      </Menu>
    </>
  );
}
