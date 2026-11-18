/**
 * Rejilla estándar de campos en diálogos (spacing 12px — evita solape de labels/helpers).
 */

import React from 'react';
import { Grid, GridProps } from '@mui/material';
import { dialog } from '../../../theme/designTokens';
import { dialogFormGridSx } from './dialogStyles';

export type DialogFormGridProps = GridProps;

export const DialogFormGrid: React.FC<DialogFormGridProps> = ({
  spacing = dialog.gridSpacing,
  sx,
  ...rest
}) => (
  <Grid
    container
    spacing={spacing}
    sx={[dialogFormGridSx(), ...(Array.isArray(sx) ? sx : sx ? [sx] : [])]}
    {...rest}
  />
);
