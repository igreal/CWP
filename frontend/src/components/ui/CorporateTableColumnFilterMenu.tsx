/**
 * Menú de filtro por columna en cabeceras de CorporateTable.
 * Incluye búsqueda para acotar opciones en listas largas.
 */

import React, { useEffect, useMemo, useState } from 'react';
import { useTranslation } from '../../i18n/useTranslation';
import {
  Box,
  Button,
  Checkbox,
  Menu,
  MenuItem,
  ListItemText,
  Typography,
  InputAdornment,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import FilterAltOffIcon from '@mui/icons-material/FilterAltOff';
import { CorporateTextField } from './CorporateTextField';

export interface CorporateTableColumnFilterOption {
  value: string;
  label: React.ReactNode;
}

export interface CorporateTableColumnFilterMenuProps {
  columnId: string;
  anchorEl: HTMLElement | null;
  open: boolean;
  onClose: () => void;
  options: CorporateTableColumnFilterOption[];
  selected: string[];
  onSelectedChange: (selected: string[]) => void;
  searchPlaceholder?: string;
  /** Sin opciones en el catálogo (lista vacía). */
  emptyOptionsMessage?: string;
  /** Hay opciones pero ninguna coincide con la búsqueda. */
  noResultsMessage?: string;
}

function optionSearchText(option: CorporateTableColumnFilterOption): string {
  const { value, label } = option;
  if (typeof label === 'string' || typeof label === 'number') {
    return `${value} ${label}`.toLowerCase();
  }
  if (label == null || typeof label === 'boolean') {
    return value.toLowerCase();
  }
  if (Array.isArray(label)) {
    return `${value} ${label.map((n) => (typeof n === 'string' || typeof n === 'number' ? n : '')).join(' ')}`.toLowerCase();
  }
  if (React.isValidElement<{ children?: React.ReactNode }>(label)) {
    const children = label.props.children;
    if (typeof children === 'string' || typeof children === 'number') {
      return `${value} ${children}`.toLowerCase();
    }
  }
  return value.toLowerCase();
}

/** Evita que el menú robe el foco al abrir (el campo de búsqueda recibe autofocus). */
const menuListProps = {
  autoFocusItem: false,
  disablePadding: true,
  'aria-labelledby': undefined as string | undefined,
};

export const CorporateTableColumnFilterMenu: React.FC<CorporateTableColumnFilterMenuProps> = ({
  columnId,
  anchorEl,
  open,
  onClose,
  options,
  selected,
  onSelectedChange,
  searchPlaceholder = 'Buscar…',
  emptyOptionsMessage = 'Sin opciones',
  noResultsMessage = 'Sin resultados',
}) => {
  const { t } = useTranslation();
  const [search, setSearch] = useState('');

  useEffect(() => {
    if (!open) {
      setSearch('');
    }
  }, [open]);

  const filteredOptions = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return options;
    return options.filter((opt) => optionSearchText(opt).includes(q));
  }, [options, search]);

  const toggleValue = (value: string) => {
    const next = selected.includes(value)
      ? selected.filter((v) => v !== value)
      : [...selected, value];
    onSelectedChange(next);
  };

  const stopMenuClose = (e: React.SyntheticEvent) => {
    e.stopPropagation();
  };

  return (
    <Menu
      id={`${columnId}-filter-menu`}
      anchorEl={anchorEl}
      open={open}
      onClose={onClose}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
      transformOrigin={{ vertical: 'top', horizontal: 'left' }}
      MenuListProps={{
        ...menuListProps,
        'aria-labelledby': `${columnId}-filter-button`,
        sx: { py: 0, minWidth: 240, maxWidth: 320 },
      }}
      slotProps={{
        paper: {
          sx: {
            maxHeight: 360,
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
          },
        },
      }}
      disableAutoFocus={false}
    >
      <Box
        sx={{
          px: 1.5,
          pt: 1.5,
          pb: 1,
          flexShrink: 0,
          borderBottom: 1,
          borderColor: 'divider',
          bgcolor: 'background.paper',
        }}
        onClick={stopMenuClose}
        onMouseDown={stopMenuClose}
        onKeyDown={stopMenuClose}
      >
        <CorporateTextField
          size="small"
          fullWidth
          placeholder={searchPlaceholder}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          autoFocus
          inputProps={{ 'aria-label': searchPlaceholder }}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <SearchIcon fontSize="small" color="action" />
              </InputAdornment>
            ),
          }}
        />
        {selected.length > 0 && (
          <Button
            size="small"
            startIcon={<FilterAltOffIcon fontSize="small" />}
            sx={{ mt: 0.75, alignSelf: 'flex-start', minWidth: 0, px: 0.5 }}
            onClick={() => onSelectedChange([])}
          >
            {t('filters.clearColumn', 'Limpiar filtro')}
          </Button>
        )}
      </Box>

      <Box sx={{ overflow: 'auto', maxHeight: 260, py: 0.5 }}>
        {options.length === 0 ? (
          <MenuItem disabled dense>
            <ListItemText
              primary={emptyOptionsMessage}
              primaryTypographyProps={{ variant: 'body2' }}
            />
          </MenuItem>
        ) : filteredOptions.length === 0 ? (
          <MenuItem disabled dense>
            <ListItemText
              primary={noResultsMessage}
              primaryTypographyProps={{ variant: 'body2' }}
            />
          </MenuItem>
        ) : (
          filteredOptions.map((opt) => (
            <MenuItem
              key={opt.value}
              dense
              onClick={(e) => {
                e.stopPropagation();
                toggleValue(opt.value);
              }}
            >
              <Checkbox
                checked={selected.includes(opt.value)}
                size="small"
                sx={{ py: 0, mr: 1 }}
                tabIndex={-1}
                disableRipple
              />
              <ListItemText
                primary={opt.label}
                primaryTypographyProps={{ variant: 'body2', noWrap: true }}
              />
            </MenuItem>
          ))
        )}
      </Box>

      {options.length > 0 && filteredOptions.length > 0 && (
        <Box
          sx={{
            px: 1.5,
            py: 0.75,
            borderTop: 1,
            borderColor: 'divider',
            flexShrink: 0,
          }}
        >
          <Typography variant="caption" color="text.secondary">
            {selected.length > 0
              ? `${selected.length} seleccionado${selected.length === 1 ? '' : 's'}`
              : `${filteredOptions.length} opción${filteredOptions.length === 1 ? '' : 'es'}`}
          </Typography>
        </Box>
      )}
    </Menu>
  );
};
