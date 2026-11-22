/**
 * CWP 5.0 · identidad visual de dónde estamos:
 * - WorkspaceBrand: logo y nombre de la empresa + rótulo del departamento (barra lateral).
 * - DepartmentBand: franja con el color del departamento en la cabecera.
 * - ContextSwitcher: selector de empresa y departamento (solo superadmin).
 */
import { useState } from 'react';
import { Box, Button, Divider, ListItemIcon, ListItemText, Menu, MenuItem, Tooltip, Typography } from '@mui/material';
import { ArrowsLeftRight, Check } from '@phosphor-icons/react';
import { useWorkspace } from '../../contexts/WorkspaceContext';
import { contrastText } from '../../services/workspaceApi';
import { colors, typography } from '../../theme/designTokens';

const mono = {
  fontFamily: typography.fontFamilyMono,
  fontSize: '11px',
  letterSpacing: '0.1em',
  lineHeight: 1.4,
  textTransform: 'uppercase' as const,
};

export function TenantLogo({ src, name, size = 28 }: { src: string | null | undefined; name: string; size?: number }) {
  if (src) {
    return (
      <Box
        component="img"
        src={src}
        alt={`Logo de ${name}`}
        sx={{ width: size, height: size, objectFit: 'contain', borderRadius: '6px', flexShrink: 0, bgcolor: 'transparent' }}
      />
    );
  }
  const initials = (name || '?')
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  return (
    <Box
      aria-hidden
      sx={{
        width: size,
        height: size,
        borderRadius: '6px',
        display: 'grid',
        placeItems: 'center',
        bgcolor: colors.sidebar.hoverBg,
        color: colors.sidebar.text,
        fontFamily: typography.fontFamilyMono,
        fontSize: Math.round(size * 0.4),
        flexShrink: 0,
      }}
    >
      {initials}
    </Box>
  );
}

export function DepartmentChip({ color, label, compact = false }: { color: string; label: string; compact?: boolean }) {
  return (
    <Box
      component="span"
      sx={{
        ...mono,
        display: 'inline-flex',
        alignItems: 'center',
        px: compact ? 1 : 1.25,
        py: 0.25,
        borderRadius: '4px',
        bgcolor: color,
        color: contrastText(color),
        fontSize: compact ? '10px' : '11px',
        maxWidth: '100%',
        overflow: 'hidden',
        textOverflow: 'ellipsis',
        whiteSpace: 'nowrap',
      }}
    >
      {label}
    </Box>
  );
}

/** Logo + empresa + rótulo del departamento, para la cabecera de la barra lateral. */
export function WorkspaceBrand({ collapsed }: { collapsed: boolean }) {
  const { info } = useWorkspace();
  if (!info?.tenant) return null;
  const t = info.tenant;
  const d = info.department;
  if (collapsed) {
    return (
      <Tooltip title={`${t.name}${d ? ` · ${d.name}` : ''}`} placement="right">
        <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.75, pb: 3 }}>
          <TenantLogo src={t.logo} name={t.name} size={30} />
          {d && <Box sx={{ width: 30, height: 4, borderRadius: 2, bgcolor: d.color }} />}
        </Box>
      </Tooltip>
    );
  }
  return (
    <Box
      sx={{
        mx: 6,
        mb: 6,
        p: 2,
        borderRadius: '10px',
        border: `1px solid ${colors.sidebar.border}`,
        borderLeft: d ? `4px solid ${d.color}` : `1px solid ${colors.sidebar.border}`,
        display: 'flex',
        alignItems: 'center',
        gap: 1.5,
        minWidth: 0,
      }}
    >
      <TenantLogo src={t.logo} name={t.name} size={32} />
      <Box sx={{ minWidth: 0, display: 'flex', flexDirection: 'column', gap: 0.5 }}>
        <Typography
          sx={{ fontSize: '14px', fontWeight: 600, color: colors.sidebar.text, lineHeight: 1.2 }}
          noWrap
          title={t.name}
        >
          {t.name}
        </Typography>
        {d && <DepartmentChip color={d.color} label={d.label || d.name} compact />}
      </Box>
    </Box>
  );
}

/** Franja de color del departamento bajo la cabecera: siempre se sabe dónde se está. */
export function DepartmentBand() {
  const { info } = useWorkspace();
  const d = info?.department;
  if (!d) return null;
  // El color de resalto es el corporativo de la empresa; el del departamento es reserva.
  const bg = info?.tenant?.brand_color || d.color;
  const fg = contrastText(bg);
  return (
    <Box
      role="status"
      aria-label={`Estás en ${info?.tenant?.name ?? ''} · ${d.name}`}
      sx={{
        height: 26,
        flexShrink: 0,
        bgcolor: bg,
        color: fg,
        display: 'flex',
        alignItems: 'center',
        gap: 1.5,
        px: { xs: 3, md: 12 },
        ...mono,
      }}
    >
      <span>{info?.tenant?.name}</span>
      <span aria-hidden>·</span>
      <strong style={{ fontWeight: 700 }}>{d.label || d.name}</strong>
      {info?.is_superadmin && (
        <Box component="span" sx={{ ml: 'auto', opacity: 0.8 }}>
          SUPERADMIN
        </Box>
      )}
    </Box>
  );
}

/** Solo el superadmin: cambia de empresa (entra en su departamento por defecto) o de departamento. */
export function ContextSwitcher() {
  const { info, switchTo } = useWorkspace();
  const [anchor, setAnchor] = useState<null | HTMLElement>(null);
  const [busy, setBusy] = useState(false);
  if (!info?.can_switch) return null;

  const go = async (tenant?: string, dept?: string) => {
    setBusy(true);
    try {
      await switchTo(tenant, dept);
    } finally {
      setBusy(false);
      setAnchor(null);
    }
  };

  return (
    <>
      <Tooltip title="Cambiar de empresa o departamento">
        <Button
          size="small"
          variant="outlined"
          startIcon={info.tenant ? <TenantLogo src={info.tenant.logo} name={info.tenant.name} size={18} /> : <ArrowsLeftRight size={16} weight="bold" />}
          onClick={(e) => setAnchor(e.currentTarget)}
          disabled={busy}
          sx={{ textTransform: 'none', maxWidth: 260 }}
          aria-haspopup="menu"
        >
          <Box component="span" sx={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {info.tenant ? `${info.tenant.name} · ${info.department?.name ?? '—'}` : 'Elegir empresa'}
          </Box>
        </Button>
      </Tooltip>
      <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)} PaperProps={{ sx: { minWidth: 280, maxHeight: 520 } }}>
        {info.tenant && (
          <Typography sx={{ ...mono, px: 2, py: 1, color: colors.text.disabled }}>Departamentos de {info.tenant.name}</Typography>
        )}
        {(info.departments || []).map((d) => (
          <MenuItem key={d.id} selected={d.id === info.department?.id} onClick={() => go(undefined, d.slug)}>
            <ListItemIcon>
              <Box sx={{ width: 14, height: 14, borderRadius: '3px', bgcolor: d.color }} />
            </ListItemIcon>
            <ListItemText primary={d.name} secondary={d.label} />
            {d.id === info.department?.id && <Check size={16} weight="bold" />}
          </MenuItem>
        ))}
        <Divider />
        <Typography sx={{ ...mono, px: 2, py: 1, color: colors.text.disabled }}>Empresas</Typography>
        {(info.tenants || []).map((t) => (
          <MenuItem key={t.id} selected={t.id === info.tenant?.id} onClick={() => go(t.slug, undefined)}>
            <ListItemIcon>
              <TenantLogo src={t.logo} name={t.name} size={20} />
            </ListItemIcon>
            <ListItemText primary={t.name} secondary={t.slug} />
            {t.id === info.tenant?.id && <Check size={16} weight="bold" />}
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}
