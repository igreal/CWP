import { Chip } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { colors } from '../../theme/designTokens';
import { formatCatalogSlug } from '../../utils/pagePermissions';

type EntityKind = 'skill' | 'knowledge' | 'agent';

const ROUTES: Record<EntityKind, string> = {
  skill: '/app/capacidades',
  knowledge: '/app/conocimiento',
  agent: '/app/agentes',
};

const CHIP_COLORS: Record<EntityKind, { bg: string; color: string }> = {
  skill: { bg: colors.primary.light, color: colors.primary.main },
  knowledge: { bg: colors.info.light, color: colors.info.main },
  agent: { bg: colors.background.secondary, color: colors.ink.main },
};

type Props = {
  kind: EntityKind;
  slug: string;
  label?: string;
  size?: 'small' | 'medium';
};

export function PlatformEntityChip({ kind, slug, label, size = 'small' }: Props) {
  const navigate = useNavigate();
  const palette = CHIP_COLORS[kind];
  // El conocimiento se navega por ruta de carpeta (área), no por slug de documento.
  const target =
    kind === 'knowledge'
      ? `${ROUTES[kind]}?path=${encodeURIComponent(`${slug}/`)}`
      : `${ROUTES[kind]}?slug=${encodeURIComponent(slug)}`;
  return (
    <Chip
      size={size}
      label={label || formatCatalogSlug(slug)}
      onClick={() => navigate(target)}
      sx={{
        bgcolor: palette.bg,
        color: palette.color,
        cursor: 'pointer',
        '&:hover': { opacity: 0.88 },
      }}
    />
  );
}
