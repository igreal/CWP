/**
 * Kiril · Sonny en la ficha del agente: vista previa de todas sus expresiones y elección de variante.
 */
import { useEffect, useState } from 'react';
import { Box, Chip, Stack, Typography } from '@mui/material';
import { CorporateButton } from '../ui';
import { colors, typography } from '../../theme/designTokens';
import { Sonny } from './Sonny';
import { AGENT_MOODS, MOODS, sonnyVariant, type SonnyMood } from './sonnyModel';

/** Semilla del avatar: slug y, si la hay, variante elegida en la ficha (igual que el backend). */
export function sonnySeedFor(slug: string, variante?: number | null): string {
  const v = Number(variante || 0);
  return v ? `${slug}#${v}` : slug;
}

/** Aproximación del slug que generará el backend, para la vista previa de un agente nuevo. */
export function slugify(text: string): string {
  return (text || 'agente')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80) || 'agente';
}

const DEMO: SonnyMood[] = ['disponible', 'pensando', 'trabajando', 'hablando', 'te_espera', 'terminado'];

export function SonnyCard({
  slug,
  variante,
  onChange,
  editable,
}: {
  slug: string;
  variante: number;
  onChange: (v: number) => void;
  editable: boolean;
}) {
  const seed = sonnySeedFor(slug, variante);
  const [pinned, setPinned] = useState<SonnyMood | null>(null);
  const [demo, setDemo] = useState(0);
  useEffect(() => {
    if (pinned) return undefined;
    const t = window.setInterval(() => setDemo((d) => (d + 1) % DEMO.length), 2600);
    return () => window.clearInterval(t);
  }, [pinned]);
  const mood = pinned ?? DEMO[demo];
  const v = sonnyVariant(seed);

  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '160px 1fr' }, gap: 5, alignItems: 'center' }}>
      <Box
        sx={{
          border: `1px solid ${colors.border.subtle}`,
          borderRadius: '12px',
          p: 3,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 1.5,
          bgcolor: colors.background.paper,
        }}
      >
        <Sonny seed={seed} mood={mood} size={120} />
        <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '10px', letterSpacing: '0.08em', color: colors.text.secondary }}>
          {MOODS[mood].label.toUpperCase()}
        </Typography>
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          {AGENT_MOODS.map((s) => (
            <Chip
              key={s}
              size="small"
              label={MOODS[s].label}
              variant={pinned === s ? 'filled' : 'outlined'}
              onClick={() => setPinned(pinned === s ? null : s)}
            />
          ))}
        </Stack>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
          {pinned ? 'Pulsa otra vez para volver a la demostración.' : 'Demostración automática; pulsa una expresión para fijarla.'}
        </Typography>
        <Stack direction="row" spacing={2} alignItems="center" sx={{ mt: 3 }} flexWrap="wrap" useFlexGap>
          <CorporateButton size="small" variant="outlined" disabled={!editable || variante <= 0} onClick={() => onChange(Math.max(0, variante - 1))}>
            Anterior
          </CorporateButton>
          <CorporateButton size="small" variant="outlined" disabled={!editable || variante >= 999} onClick={() => onChange(variante + 1)}>
            Otra variante
          </CorporateButton>
          <CorporateButton size="small" variant="text" disabled={!editable || variante === 0} onClick={() => onChange(0)}>
            Original
          </CorporateButton>
          <Typography sx={{ fontFamily: typography.fontFamilyMono, fontSize: '11px', color: colors.text.secondary }}>
            {variante ? `VARIANTE ${variante}` : 'ORIGINAL'} · {v.accessory.toUpperCase()} · {v.pattern.toUpperCase()}
          </Typography>
        </Stack>
      </Box>
    </Box>
  );
}
