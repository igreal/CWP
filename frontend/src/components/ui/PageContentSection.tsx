/**
 * Bloque de contenido de página: CorporateCard + SectionTitle opcional.
 * Patrón canónico (Actividad, Electricidad, cuadros de mando).
 */

import React from 'react';
import { Box, SxProps, Theme } from '@mui/material';
import { CorporateCard } from './CorporateCard';
import { SectionTitle } from './SectionTitle';
import { CARD_RADIUS_PX, pageSectionCardContentSx } from '../../theme/surfaceStyles';

export interface PageContentSectionProps {
  children: React.ReactNode;
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  action?: React.ReactNode;
  /** Sección que crece en layouts fullHeight (tabla fillHeight). */
  flex?: boolean;
  /** Desactivar hover en la tarjeta (listados y tablas). */
  noHover?: boolean;
  sx?: SxProps<Theme>;
  titleMb?: number;
}

export const PageContentSection: React.FC<PageContentSectionProps> = ({
  children,
  title,
  subtitle,
  action,
  flex = false,
  noHover = true,
  sx,
  titleMb = 1.5,
}) => (
  <CorporateCard
    hover={!noHover}
    sx={{
      borderRadius: CARD_RADIUS_PX,
      flexShrink: 0,
      ...(flex
        ? {
            flex: 1,
            minHeight: 0,
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
          }
        : {}),
      '& .MuiCardContent-root': {
        ...pageSectionCardContentSx,
        ...(flex
          ? {
              display: 'flex',
              flexDirection: 'column',
              flex: 1,
              minHeight: 0,
              overflow: 'hidden',
            }
          : {}),
      },
      ...sx,
    }}
  >
    {title != null ? (
      <SectionTitle title={title} subtitle={subtitle} action={action} mb={titleMb} />
    ) : null}
    {flex ? (
      <Box sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {children}
      </Box>
    ) : (
      children
    )}
  </CorporateCard>
);
