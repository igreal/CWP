import React, { useState } from 'react';
import { Menu, MenuItem, ListItemIcon, ListItemText } from '@mui/material';
import MoreVertIcon from '@mui/icons-material/MoreVert';
import { CorporateTableActionButton } from './CorporateTableActions';

export interface CorporateTableRowMenuItem {
  id: string;
  label: string;
  /** Icono outlined de `icons/` (p. ej. `<EditIcon fontSize="small" />`). */
  icon: React.ReactElement;
  onClick: () => void;
  destructive?: boolean;
  disabled?: boolean;
}

export interface CorporateTableRowMenuProps {
  items: CorporateTableRowMenuItem[];
  /** Tooltip del botón ⋮ */
  title?: string;
  disabled?: boolean;
  onMenuOpen?: (event: React.MouseEvent<HTMLElement>) => void;
}

/**
 * Menú ⋮ para filas de tabla.
 * Usar para editar (diálogo) y eliminar; el resto de acciones van como iconos directos en la celda.
 */
export const CorporateTableRowMenu: React.FC<CorporateTableRowMenuProps> = ({
  items,
  title,
  disabled,
  onMenuOpen,
}) => {
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);

  if (items.length === 0) {
    return null;
  }

  const handleOpen = (event: React.MouseEvent<HTMLElement>) => {
    event.stopPropagation();
    onMenuOpen?.(event);
    setAnchorEl(event.currentTarget);
  };

  const handleClose = () => setAnchorEl(null);

  return (
    <>
      <CorporateTableActionButton
        title={title ?? 'Acciones'}
        onClick={handleOpen}
        disabled={disabled}
      >
        <MoreVertIcon fontSize="small" />
      </CorporateTableActionButton>
      <Menu anchorEl={anchorEl} open={Boolean(anchorEl)} onClose={handleClose}>
        {items.map((item) => (
          <MenuItem
            key={item.id}
            disabled={item.disabled}
            onClick={() => {
              handleClose();
              item.onClick();
            }}
            sx={item.destructive ? { color: 'error.main' } : undefined}
          >
            <ListItemIcon sx={item.destructive ? { color: 'error.main' } : undefined}>
              {item.icon}
            </ListItemIcon>
            <ListItemText>{item.label}</ListItemText>
          </MenuItem>
        ))}
      </Menu>
    </>
  );
};
