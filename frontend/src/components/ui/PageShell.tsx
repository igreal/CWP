/**
 * Contenedor estándar de página con padding y layout homogéneos.
 */

import React from 'react';
import { Box, SxProps, Theme } from '@mui/material';
export interface PageShellProps {
  children: React.ReactNode;
  /** Ocupa el alto disponible del área principal (flex column) */
  fullHeight?: boolean;
  maxWidth?: number | string | false;
  /** Sin padding lateral — vistas a sangre (planos, 3D) */
  flush?: boolean;
  sx?: SxProps<Theme>;
}

export const PageShell: React.FC<PageShellProps> = ({
  children,
  fullHeight = false,
  maxWidth = false,
  flush = false,
  sx,
}) => (
  <Box
    sx={{
      width: '100%',
      ...(fullHeight && {
        flex: '1 1 0',
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        minHeight: 0,
        boxSizing: 'border-box',
      }),
      ...(!flush && { px: { xs: 2, md: 12 }, pt: { xs: 4, md: 8 }, pb: { xs: 6, md: 10 } }),
      ...(maxWidth ? { maxWidth } : {}),
      ...sx,
    }}
  >
    {children}
  </Box>
);
