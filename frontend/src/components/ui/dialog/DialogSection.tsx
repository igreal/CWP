/**
 * Sección de formulario dentro de un diálogo: título y subtítulo opcional (sin iconos en cabecera).
 */

import React from 'react';
import { Box, Typography } from '@mui/material';
import {
  dialogSectionHeaderSx,
  dialogSectionRootSx,
  dialogSectionSubtitleSx,
  dialogSectionTitleRowSx,
  dialogSectionTitleSx,
} from './dialogStyles';

export type DialogSectionProps = {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  /** Separador superior antes de la sección (p. ej. a partir de la segunda). */
  divider?: boolean;
  /** Rellena la altura del contenedor padre (p. ej. columna emparejada en Mi Perfil). */
  fillHeight?: boolean;
};

export const DialogSection: React.FC<DialogSectionProps> = ({
  title,
  subtitle,
  action,
  children,
  divider = false,
  fillHeight = false,
}) => (
  <Box
    component="section"
    sx={{
      ...dialogSectionRootSx(divider),
      ...(fillHeight
        ? {
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            minHeight: 0,
            height: '100%',
          }
        : {}),
    }}
  >
    <Box sx={dialogSectionHeaderSx()}>
      <Box sx={dialogSectionTitleRowSx()}>
        <Typography component="h2" sx={dialogSectionTitleSx()}>
          {title}
        </Typography>
        {subtitle ? (
          <Typography component="p" sx={dialogSectionSubtitleSx()}>
            {subtitle}
          </Typography>
        ) : null}
      </Box>
      {action ?? null}
    </Box>
    {fillHeight ? (
      <Box sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>{children}</Box>
    ) : (
      children
    )}
  </Box>
);
