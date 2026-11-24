/**
 * Título de sección dentro del bloque de contenido de una página.
 * Jerarquía por debajo del título de página (PageHeader / h2 ~22px).
 */

import React from 'react';
import { Box, Typography, SxProps, Theme } from '@mui/material';
import { dialog, typeScale, typography } from '../../theme/designTokens';

export interface SectionTitleProps {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  /** Chips, enlaces o acciones alineados a la derecha */
  action?: React.ReactNode;
  sx?: SxProps<Theme>;
  /** Margen inferior bajo la cabecera de sección */
  mb?: number;
}

export const SectionTitle: React.FC<SectionTitleProps> = ({
  title,
  subtitle,
  action,
  sx,
  mb = dialog.sectionHeaderBottomPx / 8,
}) => (
  <Box
    sx={{
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'flex-start',
      flexWrap: 'wrap',
      gap: 1,
      mb,
      ...sx,
    }}
  >
    <Box sx={{ minWidth: 0 }}>
      <Typography
        component="h3"
        sx={{
          fontFamily: typography.fontFamilyMono,
          fontSize: typeScale.caption,
          fontWeight: typography.fontWeight.regular,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          lineHeight: 1.4,
          color: 'text.primary',
          m: 0,
        }}
      >
        {title}
      </Typography>
      {subtitle ? (
        typeof subtitle === 'string' ? (
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
            {subtitle}
          </Typography>
        ) : (
          subtitle
        )
      ) : null}
    </Box>
    {action ? <Box sx={{ flexShrink: 0 }}>{action}</Box> : null}
  </Box>
);
