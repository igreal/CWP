/**
 * Fila de herramientas bajo el encabezado de página (búsqueda, filtros, acciones secundarias).
 */

import React from 'react';
import { Box, Paper, SxProps, Theme } from '@mui/material';
import { panelSurfaceSx } from '../../theme/surfaceStyles';
import { pageToolbarControlAlignSx } from '../../theme/interactiveControls';

export interface PageToolbarProps {
  children: React.ReactNode;
  /** Sin fondo ni borde — solo layout flex */
  plain?: boolean;
  sx?: SxProps<Theme>;
}

const layoutSx = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-end',
  gap: 2,
  width: '100%',
  overflow: 'visible',
  ...pageToolbarControlAlignSx,
} as const;

/** Filtros y texto resumen — alineados a la izquierda, en la misma fila. */
export const pageToolbarLeadingSx = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-end',
  gap: 2,
  flex: '1 1 auto',
  minWidth: 0,
  '& > *': {
    flex: '0 0 auto',
    maxWidth: '100%',
  },
} as const;

/** Botones de acción — alineados a la derecha de la toolbar. */
export const pageToolbarActionsSx = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-end',
  gap: 1,
  ml: 'auto',
  flex: '0 0 auto',
} as const;

export const PageToolbarLeading: React.FC<{ children: React.ReactNode; sx?: SxProps<Theme> }> = ({
  children,
  sx,
}) => <Box sx={{ ...pageToolbarLeadingSx, ...sx }}>{children}</Box>;

export const PageToolbarActions: React.FC<{ children: React.ReactNode; sx?: SxProps<Theme> }> = ({
  children,
  sx,
}) => <Box sx={{ ...pageToolbarActionsSx, ...sx }}>{children}</Box>;

export const PageToolbar: React.FC<PageToolbarProps> = ({ children, plain = false, sx }) => {
  if (plain) {
    return (
      <Box sx={{ ...layoutSx, ...sx }}>
        {children}
      </Box>
    );
  }

  const paper = (
    <Paper variant="outlined" sx={(theme) => panelSurfaceSx(theme)}>
      <Box sx={layoutSx}>{children}</Box>
    </Paper>
  );

  return sx ? <Box sx={sx}>{paper}</Box> : paper;
};
