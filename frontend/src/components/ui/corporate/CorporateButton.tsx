/**
 * CorporateButton — botón estandarizado CWP
 */

import React from 'react';
import { Button, ButtonProps, CircularProgress } from '@mui/material';
import { useTheme } from '@mui/material/styles';
import {
  getCorporateButtonStyles,
  getCorporateButtonDestructiveFilledStyles,
  getCorporateButtonWarningFilledStyles,
  getCorporateButtonFilterPresetStyles,
  type CorporateButtonVariant,
  type FilterPresetTone,
} from '../../../theme/buttonStyles';

export type CorporateButtonColorVariant =
  | CorporateButtonVariant
  | 'destructiveFilled'
  | 'warningFilled'
  | 'accent'
  | 'toolbar'
  | 'filterPreset';

interface CorporateButtonProps extends ButtonProps {
  colorVariant?: CorporateButtonColorVariant;
  filterPresetTone?: FilterPresetTone;
  filterPresetActive?: boolean;
  loading?: boolean;
  loadingLabel?: React.ReactNode;
}

export const CorporateButton: React.FC<CorporateButtonProps> = ({
  colorVariant: colorVariantProp,
  filterPresetTone = 'neutral',
  filterPresetActive,
  loading = false,
  loadingLabel,
  size = 'medium',
  variant: muiVariant,
  color: colorProp,
  disabled,
  startIcon,
  children,
  sx,
  ...props
}) => {
  const theme = useTheme();
  const colorVariant =
    colorVariantProp ??
    (colorProp === 'error'
      ? 'destructiveFilled'
      : colorProp === 'warning'
        ? 'warningFilled'
        : colorProp === 'inherit'
          ? 'cancel'
          : 'primary');

  let variant: ButtonProps['variant'] = 'contained';
  let buttonStyles: object = {};

  if (colorVariant === 'destructiveFilled') {
    variant = 'contained';
    buttonStyles = getCorporateButtonDestructiveFilledStyles();
  } else if (colorVariant === 'warningFilled') {
    variant = 'contained';
    buttonStyles = getCorporateButtonWarningFilledStyles();
  } else if (colorVariant === 'toolbar') {
    variant = 'outlined';
  } else if (colorVariant === 'filterPreset') {
    variant = filterPresetActive === undefined ? 'outlined' : filterPresetActive ? 'contained' : 'outlined';
    buttonStyles = getCorporateButtonFilterPresetStyles(
      filterPresetTone,
      filterPresetActive,
      theme.palette.mode === 'dark',
    );
  } else if (colorVariant === 'primary') {
    variant = 'contained';
  } else {
    const effectiveVariant = colorVariant === 'accent' ? 'primary' : colorVariant;
    buttonStyles = getCorporateButtonStyles(effectiveVariant as CorporateButtonVariant);
    variant = 'outlined';
  }

  const effectiveStartIcon = loading ? <CircularProgress size={16} color="inherit" /> : startIcon;
  const effectiveChildren = loading && loadingLabel != null ? loadingLabel : children;

  return (
    <Button
      {...props}
      disabled={disabled || loading}
      startIcon={effectiveStartIcon}
      variant={muiVariant ?? variant}
      size={size}
      sx={{
        ...buttonStyles,
        ...sx,
      }}
    >
      {effectiveChildren}
    </Button>
  );
};
