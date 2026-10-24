/**
 * Franja de KPIs compacta (una sola línea, ~30px): valor + etiqueta en píldora.
 * Pensada para pantallas de trabajo donde el contenido principal necesita el alto
 * (p. ej. Herramientas / MCP). Las líneas secundarias (extras) van en tooltip.
 */

import React from 'react';
import { Box, SxProps, Theme, Tooltip, Typography } from '@mui/material';
import { colors, typography } from '../../theme/designTokens';
import { resolveKpiStripItem, toneCellSx } from '../../utils/kpiStatus';
import type { KpiStripItem } from './KpiStrip';

export interface KpiCompactItem extends KpiStripItem {
  /** Contenido del tooltip; si falta se usan los extras. */
  hint?: React.ReactNode;
  /** Si la píldora actúa de filtro, se marca como activa. */
  active?: boolean;
  onClick?: () => void;
}

export interface KpiCompactStripProps {
  items: KpiCompactItem[];
  sx?: SxProps<Theme>;
}

export const KpiCompactStrip: React.FC<KpiCompactStripProps> = ({ items, sx }) => (
  <Box
    sx={[
      { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 0.75 },
      ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
    ]}
  >
    {items.map((item) => {
      const r = resolveKpiStripItem(item);
      const tip = item.hint ?? (r.extras?.length ? (
        <Box>
          {r.extras.map((line, i) => (
            <Box key={i}>{line}</Box>
          ))}
        </Box>
      ) : null);
      const pill = (
        <Box
          component={item.onClick ? 'button' : 'div'}
          onClick={item.onClick}
          sx={{
            display: 'inline-flex',
            alignItems: 'baseline',
            gap: 0.75,
            px: 1.25,
            py: 0.375,
            borderRadius: 999,
            border: `1px solid ${item.active ? colors.border.strong : colors.border.subtle}`,
            bgcolor: item.active ? colors.background.secondary : 'background.paper',
            cursor: item.onClick ? 'pointer' : tip ? 'help' : 'default',
            ...(item.onClick ? { '&:hover': { borderColor: colors.border.strong } } : {}),
            ...(r.tone ? toneCellSx(r.tone) : {}),
          }}
        >
          <Typography
            component="span"
            sx={{
              fontFamily: typography.fontFamilyMono,
              fontSize: '14px',
              fontWeight: 700,
              lineHeight: 1.4,
              color: r.valueColor ?? 'text.primary',
            }}
          >
            {r.value}
            {r.unit ? ` ${r.unit}` : ''}
          </Typography>
          <Typography
            component="span"
            sx={{
              fontFamily: typography.fontFamilyMono,
              fontSize: '10.5px',
              letterSpacing: '0.06em',
              textTransform: 'uppercase',
              color: 'text.secondary',
              fontWeight: 600,
              whiteSpace: 'nowrap',
            }}
          >
            {r.label}
          </Typography>
        </Box>
      );
      return tip ? (
        <Tooltip key={String(item.label)} title={tip} arrow>
          {pill}
        </Tooltip>
      ) : (
        <React.Fragment key={String(item.label)}>{pill}</React.Fragment>
      );
    })}
  </Box>
);
