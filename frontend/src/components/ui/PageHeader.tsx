/**
 * Encabezado estándar de página Kiril.
 */

import React from 'react';
import { Box, Stack, Typography, SxProps, Theme } from '@mui/material';
import { CorporateTitle } from './CorporateTitle';
import { colors } from '../../theme/designTokens';
import { pageHeaderSlotSx, resumenEyebrowSx } from '../../theme/surfaceStyles';

export interface PageHeaderProps {
  title: React.ReactNode;
  eyebrow?: string;
  subtitle?: React.ReactNode;
  breadcrumbs?: React.ReactNode;
  actions?: React.ReactNode;
  toolbar?: React.ReactNode;
  footer?: React.ReactNode;
  sx?: SxProps<Theme>;
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  eyebrow,
  subtitle,
  breadcrumbs,
  actions,
  toolbar,
  footer,
  sx,
}) => (
  <Box component="header" sx={{ mb: 3, flexShrink: 0, ...sx }}>
    {breadcrumbs ? <Box sx={{ mb: 1.5 }}>{breadcrumbs}</Box> : null}

    <Stack
      direction={{ xs: 'column', md: 'row' }}
      justifyContent="space-between"
      alignItems={{ xs: 'stretch', md: 'center' }}
      spacing={2}
    >
      <Box sx={{ flex: 1, minWidth: 0 }}>
        {eyebrow ? (
          <Typography variant="overline" display="block" sx={{ ...resumenEyebrowSx(), mb: 0.75 }}>
            {eyebrow}
          </Typography>
        ) : null}
        {typeof title === 'string' ? (
          <CorporateTitle
            level="h2"
            variant="editorialSubtle"
            sx={{
              mb: subtitle ? 0.5 : 0,
              pb: 0.75,
              display: 'inline-block',
              borderBottom: `2px solid ${colors.primary.main}`,
            }}
          >
            {title}
          </CorporateTitle>
        ) : (
          title
        )}
        {subtitle ? (
          <Box sx={{ mt: 0.5, minWidth: 0, maxWidth: '100%' }}>
            {typeof subtitle === 'string' ? (
              <Typography variant="body2" color="text.secondary">
                {subtitle}
              </Typography>
            ) : (
              subtitle
            )}
          </Box>
        ) : null}
      </Box>

      {actions ? (
        <Stack
          direction="row"
          spacing={1}
          alignItems="center"
          flexWrap="wrap"
          useFlexGap
          sx={{ flexShrink: 0, justifyContent: { xs: 'flex-start', md: 'flex-end' } }}
        >
          {actions}
        </Stack>
      ) : null}
    </Stack>

    {toolbar ? <Box sx={pageHeaderSlotSx}>{toolbar}</Box> : null}
    {footer ? <Box sx={pageHeaderSlotSx}>{footer}</Box> : null}
  </Box>
);
