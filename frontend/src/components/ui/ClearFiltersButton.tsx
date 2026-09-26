/**
 * Botón compacto (solo icono) para limpiar filtros de página (toolbar / FilterBar).
 */

import React from 'react';
import { IconButton, Tooltip } from '@mui/material';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import { toolbarIconButtonSx } from '../../theme/interactiveControls';

export interface ClearFiltersButtonProps {
  visible?: boolean;
  onClick: () => void;
  size?: 'small' | 'medium';
  disabled?: boolean;
  title?: string;
}

export const ClearFiltersButton: React.FC<ClearFiltersButtonProps> = ({
  visible = true,
  onClick,
  size = 'small',
  disabled = false,
  title = 'Limpiar filtros',
}) => {
  if (!visible) {
    return null;
  }

  return (
    <Tooltip title={title} arrow>
      <IconButton
        size={size}
        onClick={onClick}
        disabled={disabled}
        aria-label={title}
        sx={toolbarIconButtonSx}
      >
        <FilterAltOffIcon fontSize="small" />
      </IconButton>
    </Tooltip>
  );
};
