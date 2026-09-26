import React from 'react';
import { Box, IconButton, TableCell, Tooltip } from '@mui/material';
import type { IconButtonProps, SxProps, TableCellProps, Theme } from '@mui/material';
import { corporateTableActionsCellSx } from './corporateTableStyles';

export interface CorporateTableActionsCellProps extends TableCellProps {
  children: React.ReactNode;
}

function actionsAlignSx(align: TableCellProps['align']): SxProps<Theme> | null {
  if (align === 'left') {
    return {
      textAlign: 'left',
      '& .corporate-table-actions': {
        display: 'flex',
        width: '100%',
        justifyContent: 'flex-start',
      },
    };
  }
  if (align === 'right') {
    return {
      textAlign: 'right',
      '& .corporate-table-actions': {
        display: 'flex',
        width: '100%',
        justifyContent: 'flex-end',
      },
    };
  }
  return null;
}

/** Celda de columna Acciones: iconos de acción directa + menú ⋮ para editar (diálogo) / eliminar. */
export const CorporateTableActionsCell: React.FC<CorporateTableActionsCellProps> = ({
  align = 'center',
  children,
  sx,
  ...rest
}) => (
  <TableCell
    align={align}
    sx={[
      corporateTableActionsCellSx,
      actionsAlignSx(align),
      ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
    ]}
    {...rest}
  >
    <Box component="span" className="corporate-table-actions">
      {children}
    </Box>
  </TableCell>
);

export interface CorporateTableActionButtonProps extends Omit<IconButtonProps, 'title'> {
  /** Texto del tooltip (obligatorio para accesibilidad). */
  title: string;
  children: React.ReactNode;
}

/** Botón de acción en tabla: `size="small"`, tooltip y envoltorio para estado disabled. */
export const CorporateTableActionButton: React.FC<CorporateTableActionButtonProps> = ({
  title,
  children,
  disabled,
  ...iconButtonProps
}) => (
  <Tooltip title={title}>
    <span>
      <IconButton size="small" disabled={disabled} {...iconButtonProps}>
        {children}
      </IconButton>
    </span>
  </Tooltip>
);
