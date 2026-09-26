import React from 'react';
import { ButtonProps } from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { CorporateButton } from './corporate/CorporateButton';

export type RefreshButtonProps = Omit<ButtonProps, 'variant' | 'startIcon' | 'colorVariant'>;

export const RefreshButton: React.FC<RefreshButtonProps> = ({
  children = 'Actualizar',
  size = 'small',
  ...rest
}) => (
  <CorporateButton colorVariant="toolbar" size={size} startIcon={<RefreshIcon />} {...rest}>
    {children}
  </CorporateButton>
);
