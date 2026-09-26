/**
 * Búsqueda compacta en toolbars (32px).
 * OutlinedInput directo — sin TextField/notch de label flotante.
 */

import React from 'react';
import { InputAdornment, OutlinedInput, SxProps, Theme } from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import { searchOutlinedInputSx } from '../../theme/interactiveControls';

export type CorporateToolbarSearchFieldProps = {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  fullWidth?: boolean;
  endAdornment?: React.ReactNode;
  sx?: SxProps<Theme>;
  inputProps?: React.InputHTMLAttributes<HTMLInputElement>;
};

export const CorporateToolbarSearchField: React.FC<CorporateToolbarSearchFieldProps> = ({
  value,
  onChange,
  placeholder = 'Buscar…',
  disabled,
  fullWidth,
  endAdornment,
  sx,
  inputProps,
}) => (
  <OutlinedInput
    size="small"
    value={value}
    onChange={(e) => onChange(e.target.value)}
    placeholder={placeholder}
    disabled={disabled}
    fullWidth={fullWidth}
    notched={false}
    startAdornment={
      <InputAdornment position="start">
        <SearchIcon sx={{ fontSize: 18, color: 'text.secondary' }} />
      </InputAdornment>
    }
    endAdornment={endAdornment}
    inputProps={inputProps}
    sx={[
      searchOutlinedInputSx,
      fullWidth ? { width: '100%' } : {},
      ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
    ]}
  />
);
