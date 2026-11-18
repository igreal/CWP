/**
 * Componente Card Corporativo
 * Card reutilizable con estilos corporativos y efectos hover
 */

import React from 'react';
import { Card, CardContent, CardProps, useTheme } from '@mui/material';
import { createCardStyles } from '../../theme/utils';
import { pageSectionCardContentSx } from '../../theme/surfaceStyles';

interface CorporateCardProps extends CardProps {
  children: React.ReactNode;
  hover?: boolean;
}

export const CorporateCard: React.FC<CorporateCardProps> = ({
  children,
  hover = true,
  sx,
  ...props
}) => {
  const theme = useTheme();
  const cardStyles = createCardStyles(theme);

  return (
    <Card
      {...props}
      sx={{
        ...cardStyles,
        '& .MuiCardContent-root': pageSectionCardContentSx,
        ...(hover && {
          '&:hover': {
            ...cardStyles['&:hover'],
          },
        }),
        ...sx,
      }}
    >
      <CardContent>{children}</CardContent>
    </Card>
  );
};













