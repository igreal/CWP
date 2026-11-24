/**
 * Franja de KPIs reutilizable — valores destacados con etiqueta secundaria.
 */

import React from 'react';
import { Box, Divider, Grid, Stack, SxProps, Theme, Typography } from '@mui/material';
import { colors, kpi as kpiTokens, typography } from '../../theme/designTokens';
import { brandCardShadow, CARD_RADIUS_PX } from '../../theme/surfaceStyles';
import {
  resolveKpiStripItem,
  toneCellSx,
  type KpiResultIntent,
  type KpiStripTone,
} from '../../utils/kpiStatus';
import { CorporateCard } from './CorporateCard';

export type { KpiResultIntent, KpiStripTone };

export interface KpiStripItem {
  value: React.ReactNode;
  unit?: string;
  label: React.ReactNode;
  /** Líneas secundarias bajo la etiqueta (p. ej. YoY o % respecto a total). */
  extras?: React.ReactNode[];
  /** Resultado evaluado: colorea valor y fondo de tarjeta si no hay tone/valueColor explícitos. */
  intent?: KpiResultIntent;
  tone?: KpiStripTone;
  /** Color del valor (p. ej. warning.main para alertas hidráulicas). */
  valueColor?: string;
}

export interface KpiStripProps {
  items: KpiStripItem[];
  /** inline: fila con separadores (resumen Actividad); grid: celdas en rejilla */
  layout?: 'inline' | 'grid';
  /**
   * Columnas en md cuando layout=grid (12 / md = tarjetas por fila).
   * `auto`: reparte el ancho entre tarjetas (12÷n si divide, si no flex igual).
   * Por defecto 2 (6 KPIs/fila).
   */
  md?: number | 'auto';
  /** Notas al pie bajo la rejilla (p. ej. tarifa o factor CO₂ en FV). */
  footnotes?: React.ReactNode[];
  /** Separación superior bajo toolbar (desactivar si hay título de bloque encima). */
  leadInSpacing?: boolean;
  /** muted: fondo suave; card: CorporateCard por KPI (p. ej. Instalaciones, Electricidad resumen diario). */
  cellVariant?: 'muted' | 'card';
  sx?: SxProps<Theme>;
}

function leadInSx(enabled: boolean | undefined): SxProps<Theme> {
  return enabled === false ? {} : { mt: kpiTokens.blockMarginTop };
}

/** Panel único cuando todos los KPI van en la misma franja (layout inline). */
function kpiInlinePanelSx(): SxProps<Theme> {
  return {
    border: `1px solid ${colors.border.subtle}`,
    borderRadius: CARD_RADIUS_PX,
    bgcolor: 'background.paper',
    boxShadow: brandCardShadow.sm,
    px: kpiTokens.inlinePanelPaddingX,
    py: kpiTokens.inlinePanelPaddingY,
  };
}

const KpiValue: React.FC<{ value: React.ReactNode; unit?: string; valueColor?: string }> = ({
  value,
  unit,
  valueColor,
}) => (
  <Typography
    component="div"
    sx={{
      fontFamily: typography.fontFamilyHighlight,
      fontSize: '30px',
      fontWeight: kpiTokens.valueFontWeight,
      lineHeight: 1.15,
      letterSpacing: '-0.01em',
      color: valueColor ?? 'text.primary',
    }}
  >
    {value}
    {unit ? (
      <Typography component="span" variant="caption" color="text.secondary" sx={{ fontWeight: 400, ml: 1 }}>
        {unit}
      </Typography>
    ) : null}
  </Typography>
);

const KpiLabel: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <Typography
    variant="caption"
    color="text.secondary"
    sx={{
      display: 'block',
      mt: 1,
      fontFamily: typography.fontFamilyMono,
      fontSize: '11px',
      letterSpacing: '0.08em',
      textTransform: 'uppercase',
      fontWeight: kpiTokens.labelFontWeight,
      lineHeight: 1.35,
    }}
  >
    {children}
  </Typography>
);

function kpiCellCardSx(tone: KpiStripTone | undefined): SxProps<Theme> {
  return {
    height: '100%',
    borderRadius: CARD_RADIUS_PX,
    ...(tone ? toneCellSx(tone) : {}),
    '& .MuiCardContent-root': {
      p: kpiTokens.cellCardPadding,
      '&:last-child': { pb: kpiTokens.cellCardPadding },
    },
  };
}

const KpiGridCell: React.FC<{ item: KpiStripItem; cellVariant: 'muted' | 'card' }> = ({
  item,
  cellVariant,
}) => {
  const resolved = resolveKpiStripItem(item);
  const content = (
    <>
      <KpiValue value={resolved.value} unit={resolved.unit} valueColor={resolved.valueColor} />
      <KpiLabel>{resolved.label}</KpiLabel>
      {resolved.extras?.map((line, i) => (
        <Typography
          key={i}
          variant="caption"
          color="text.secondary"
          sx={{
            display: 'block',
            mt: kpiTokens.extraMarginTop,
            lineHeight: 1.2,
            fontWeight: 600,
          }}
        >
          {line}
        </Typography>
      ))}
    </>
  );

  if (cellVariant === 'card') {
    return (
      <CorporateCard hover={false} sx={kpiCellCardSx(resolved.tone)}>
        {content}
      </CorporateCard>
    );
  }

  return (
    <Box
      sx={{
        p: kpiTokens.cellPadding,
        borderRadius: 1,
        height: '100%',
        ...toneCellSx(resolved.tone),
      }}
    >
      {content}
    </Box>
  );
};

/** md de rejilla MUI cuando n tarjetas ocupan exactamente 12 columnas; si no, reparto flex. */
export function resolveKpiStripGridMd(
  itemCount: number,
  md: number | 'auto',
): number | 'flex' {
  if (md !== 'auto') return md;
  if (itemCount > 0 && 12 % itemCount === 0) return 12 / itemCount;
  return 'flex';
}

export const KpiStrip: React.FC<KpiStripProps> = ({
  items,
  layout = 'inline',
  md = 2,
  footnotes,
  leadInSpacing = false,
  cellVariant = 'card',
  sx,
}) => {
  const gridRootSx = (sx ? [leadInSx(leadInSpacing), sx] : leadInSx(leadInSpacing)) as SxProps<Theme>;
  const inlineRootSx = (
    sx ? [kpiInlinePanelSx(), leadInSx(leadInSpacing), sx] : [kpiInlinePanelSx(), leadInSx(leadInSpacing)]
  ) as SxProps<Theme>;

  if (layout === 'grid') {
    const gridSpacing = cellVariant === 'card' ? kpiTokens.gridSpacingCard : kpiTokens.gridSpacing;
    const resolvedMd = resolveKpiStripGridMd(items.length, md);

    if (resolvedMd === 'flex') {
      const gap = gridSpacing;
      return (
        <Box sx={gridRootSx}>
          <Box
            sx={{
              display: 'flex',
              flexWrap: 'wrap',
              gap,
              width: '100%',
              '& > *': {
                flex: {
                  xs: '1 1 calc(50% - 8px)',
                  sm: `1 1 calc(${100 / Math.max(items.length, 1)}% - 12px)`,
                },
                minWidth: { xs: 136, sm: 0 },
              },
            }}
          >
            {items.map((item) => (
              <Box key={String(item.label)} sx={{ minWidth: 0 }}>
                <KpiGridCell item={item} cellVariant={cellVariant} />
              </Box>
            ))}
          </Box>
          {footnotes?.length ? (
            <Stack spacing={0.25} sx={{ mt: kpiTokens.footnotesMarginTop }}>
              {footnotes.map((note, i) => (
                <Typography key={i} variant="caption" color="text.secondary" sx={{ lineHeight: 1.3 }}>
                  {note}
                </Typography>
              ))}
            </Stack>
          ) : null}
        </Box>
      );
    }

    return (
      <Box sx={gridRootSx}>
        <Grid container spacing={gridSpacing}>
          {items.map((item) => (
            <Grid
              item
              xs={6}
              sm={resolvedMd <= 2 ? 4 : 6}
              md={resolvedMd}
              key={String(item.label)}
            >
              <KpiGridCell item={item} cellVariant={cellVariant} />
            </Grid>
          ))}
        </Grid>
        {footnotes?.length ? (
          <Stack spacing={0.25} sx={{ mt: kpiTokens.footnotesMarginTop }}>
            {footnotes.map((note, i) => (
              <Typography key={i} variant="caption" color="text.secondary" sx={{ lineHeight: 1.3 }}>
                {note}
              </Typography>
            ))}
          </Stack>
        ) : null}
      </Box>
    );
  }

  return (
    <Box sx={inlineRootSx}>
      <Stack
        direction="row"
        spacing={kpiTokens.inlineSpacing}
        sx={{ flexWrap: 'wrap', rowGap: 1 }}
        divider={<Divider orientation="vertical" flexItem />}
      >
        {items.map((item) => {
          const resolved = resolveKpiStripItem(item);
          return (
          <Box key={String(item.label)}>
            <KpiValue value={resolved.value} unit={resolved.unit} valueColor={resolved.valueColor} />
            <KpiLabel>{resolved.label}</KpiLabel>
            {resolved.extras?.map((line, i) => (
              <Typography
                key={i}
                variant="caption"
                color="text.secondary"
                sx={{
                  display: 'block',
                  mt: kpiTokens.extraMarginTop,
                  lineHeight: 1.2,
                  fontWeight: 600,
                }}
              >
                {line}
              </Typography>
            ))}
          </Box>
          );
        })}
      </Stack>
    </Box>
  );
};
