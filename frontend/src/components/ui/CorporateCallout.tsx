/**
 * Aviso compacto con borde lateral (marca / info / warning). Cuerpo en 14px vía body2.
 */

import React from 'react';
import { Box, Typography, SxProps, Theme } from '@mui/material';
import { compactCalloutSx, type CompactCalloutVariant } from '../../theme/surfaceStyles';

export interface CorporateCalloutProps {
  variant?: CompactCalloutVariant;
  children: React.ReactNode;
  sx?: SxProps<Theme>;
}

export const CorporateCallout: React.FC<CorporateCalloutProps> = ({
  variant = 'brand',
  children,
  sx,
}) => (
  <Box sx={[compactCalloutSx(variant), ...(sx ? (Array.isArray(sx) ? sx : [sx]) : [])]}>
    {typeof children === 'string' ? (
      <Typography variant="body2" color="text.primary">
        {children}
      </Typography>
    ) : (
      children
    )}
  </Box>
);
