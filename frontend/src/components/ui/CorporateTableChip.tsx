/**
 * Chip estándar para celdas de CorporateTable — paleta badge unificada.
 */

import React from 'react';
import { Chip, type ChipProps } from '@mui/material';
import {
  getCategoricalChipIntent,
  getTableChipShapeSx,
  getTableChipSx,
  getTableChipSxByIndex,
  muiChipColorToIntent,
  type TableChipIntent,
} from '../../theme/tableChipStyles';
import { resolveTableChipDisplayLabel } from '../../utils/tableChipUtils';
import { getTruncatedTooltipTitle, TruncatedTooltip } from './TruncatedTooltip';

export type { TableChipIntent };

export interface CorporateTableChipProps extends Omit<ChipProps, 'size' | 'color'> {
  label: React.ReactNode;
  /** Semántica de color; si se omite y hay `color` legacy, se infiere. */
  intent?: TableChipIntent;
  /** @deprecated Usar `intent`. Se mapea a intent corporativo. */
  color?: ChipProps['color'];
  variant?: 'filled' | 'outlined';
  /** Color categórico estable por índice (familias, ubicaciones). */
  categoricalIndex?: number;
}

export const CorporateTableChip: React.FC<CorporateTableChipProps> = ({
  label,
  intent,
  color,
  variant = 'filled', // filled y outlined comparten paleta suave; outlined solo refuerza el borde
  categoricalIndex,
  icon,
  onClick,
  clickable,
  onDelete,
  sx,
  ...rest
}) => {
  const interactive = Boolean(
    onClick || clickable || onDelete || (rest as { component?: unknown }).component === 'button'
  );
  const resolvedIntent =
    intent ??
    (categoricalIndex !== undefined
      ? undefined
      : muiChipColorToIntent(color ?? 'default'));

  const chipSx =
    categoricalIndex !== undefined
      ? getTableChipSxByIndex(categoricalIndex, variant === 'outlined')
      : getTableChipSx(resolvedIntent ?? 'neutral', variant === 'outlined');

  const chipIntentAttr =
    categoricalIndex !== undefined
      ? getCategoricalChipIntent(categoricalIndex)
      : (resolvedIntent ?? 'neutral');

  const displayLabel = resolveTableChipDisplayLabel(label);
  const chipLabel = (
    <TruncatedTooltip title={getTruncatedTooltipTitle(displayLabel)}>
      {displayLabel}
    </TruncatedTooltip>
  );

  return (
    <Chip
      size="small"
      className="corporate-table-chip"
      data-chip-intent={chipIntentAttr}
      label={chipLabel}
      icon={icon}
      variant={variant}
      onClick={onClick}
      clickable={interactive ? (clickable ?? true) : clickable}
      onDelete={onDelete}
      {...rest}
      sx={[
        chipSx,
        getTableChipShapeSx({ interactive }),
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
    />
  );
};
