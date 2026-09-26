import {
  Badge,
  Box,
  IconButton,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
} from '@mui/material';
import NotificationsNoneIcon from '@mui/icons-material/NotificationsNone';
import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import { InboxItem } from '../types/inbox';
import { colors, typeScale } from '../theme/designTokens';

const POLL_INTERVAL_MS = 60_000;
const ACTIONABLE_TYPES = new Set(['approval', 'input', 'escalation', 'close']);

const TYPE_LABEL: Record<string, string> = {
  approval: 'Aprobación pendiente',
  input: 'Datos solicitados',
  escalation: 'Ciclo escalado',
  close: 'Cierre propuesto',
};

/** Campana del header: acciones de ciclos pendientes del usuario, con link a pantalla completa. */
export function PendingActionsBell() {
  const [items, setItems] = useState<InboxItem[]>([]);
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const refresh = useCallback(async () => {
    try {
      const summary = await apiService.getInboxSummary();
      setItems(summary.items.filter((it) => !it.resolved && ACTIONABLE_TYPES.has(it.item_type)));
    } catch {
      // Sin permiso de inbox o error transitorio: la campana simplemente no muestra nada.
      setItems([]);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, POLL_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [refresh]);

  // Al navegar (p. ej. tras resolver una aprobación) refrescamos el contador.
  useEffect(() => {
    refresh();
  }, [location.pathname, refresh]);

  const handleItemClick = (item: InboxItem) => {
    setAnchor(null);
    if (item.run_id) {
      navigate(`/app/inbox/runs/${item.run_id}`);
    } else {
      navigate('/app/inbox');
    }
  };

  return (
    <>
      <Tooltip title={items.length ? `${items.length} acciones pendientes` : 'Sin acciones pendientes'}>
        <IconButton
          size="small"
          aria-label="Acciones pendientes"
          onClick={(e) => {
            refresh();
            setAnchor(e.currentTarget);
          }}
        >
          <Badge badgeContent={items.length} color="error" max={9}>
            <NotificationsNoneIcon sx={{ fontSize: 22 }} />
          </Badge>
        </IconButton>
      </Tooltip>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        slotProps={{ paper: { sx: { width: 360, maxHeight: 420 } } }}
      >
        {items.length === 0 && (
          <MenuItem disabled sx={{ opacity: 1 }}>
            <Typography variant="body2" color="text.secondary">
              No tienes acciones pendientes.
            </Typography>
          </MenuItem>
        )}
        {items.map((item) => (
          <MenuItem
            key={item.id}
            onClick={() => handleItemClick(item)}
            sx={{ alignItems: 'flex-start', gap: 1.2, py: 1.1, whiteSpace: 'normal' }}
          >
            <Typography sx={{ fontSize: 18, lineHeight: 1.3 }}>{item.icon ?? '🔔'}</Typography>
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontSize: typeScale.body, fontWeight: 600, lineHeight: 1.35 }}>{item.title}</Typography>
              <Typography sx={{ fontSize: typeScale.caption, color: colors.text.secondary }}>
                {TYPE_LABEL[item.item_type] ?? item.item_type}
                {item.agent_name ? ` · ${item.agent_name}` : ''}
                {item.when_label ? ` · ${item.when_label}` : ''}
              </Typography>
            </Box>
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}
