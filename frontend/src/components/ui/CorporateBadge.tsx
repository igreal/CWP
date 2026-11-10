import React from 'react';
import { Chip, ChipProps, useTheme, Theme } from '@mui/material';
import AdminPanelSettingsIcon from '@mui/icons-material/AdminPanelSettings';
import PersonIcon from '@mui/icons-material/Person';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CancelIcon from '@mui/icons-material/Cancel';
import VerifiedUserIcon from '@mui/icons-material/VerifiedUser';
import WarningIcon from '@mui/icons-material/Warning';
import ShieldIcon from '@mui/icons-material/Shield';
import ImageIcon from '@mui/icons-material/Image';
import { alphaColor, control, typography } from '../../theme/designTokens';

export type BadgeVariant = 'role' | 'status' | 'verified' | 'system' | 'custom' | 'image';

export type BadgeType =
  | 'role-admin'
  | 'role-super_admin'
  | 'role-user'
  | 'role-custom'
  | 'status-active'
  | 'status-inactive'
  | 'verified-yes'
  | 'verified-no'
  | 'system-yes'
  | 'system-no'
  | 'custom-primary'
  | 'custom-success'
  | 'custom-warning'
  | 'custom-error'
  | 'custom-info'
  | 'image';

interface CorporateBadgeProps extends Omit<ChipProps, 'color' | 'variant'> {
  variant?: BadgeVariant;
  type?: BadgeType;
  showIcon?: boolean;
  gradient?: boolean;
  shadow?: boolean;
}

const getIconForType = (type?: BadgeType): React.ReactElement | undefined => {
  if (!type) return undefined;
  const iconProps = { fontSize: 'small' as const };

  switch (type) {
    case 'role-admin':
    case 'role-super_admin':
      return <AdminPanelSettingsIcon {...iconProps} />;
    case 'role-user':
      return <PersonIcon {...iconProps} />;
    case 'status-active':
      return <CheckCircleIcon {...iconProps} />;
    case 'status-inactive':
      return <CancelIcon {...iconProps} />;
    case 'verified-yes':
      return <VerifiedUserIcon {...iconProps} />;
    case 'verified-no':
      return <WarningIcon {...iconProps} />;
    case 'system-yes':
      return <ShieldIcon {...iconProps} />;
    case 'image':
      return <ImageIcon {...iconProps} />;
    default:
      return undefined;
  }
};

interface BadgeStyleResult {
  fontWeight: number;
  fontSize: string;
  height: number;
  borderRadius: string;
  backgroundColor?: string;
  color?: string;
  border?: string;
  boxShadow?: string;
}

const getStylesForType = (type: BadgeType, theme: Theme, shadow?: boolean): BadgeStyleResult => {
  const baseStyles: BadgeStyleResult = {
    fontWeight: typography.fontWeight.semibold,
    fontSize: typography.fontSize.small,
    height: control.heightDense,
    borderRadius: `${control.radius}px`,
  };

  if (shadow) {
    baseStyles.boxShadow = 'none';
  }

  const badge = theme.custom.colors.badge;

  switch (type) {
    case 'role-admin':
      return {
        ...baseStyles,
        backgroundColor: badge.accent.vibrant,
        color: badge.accent.contrastText,
        border: `1px solid ${alphaColor(badge.accent.main, 0.2)}`,
      };
    case 'role-super_admin':
      return {
        ...baseStyles,
        backgroundColor: badge.accentSecondary.vibrant,
        color: badge.accentSecondary.contrastText,
        border: `1px solid ${alphaColor(badge.accentSecondary.main, 0.2)}`,
      };
    case 'role-user':
      return {
        ...baseStyles,
        backgroundColor: badge.info.vibrant,
        color: badge.info.contrastText,
        border: `1px solid ${alphaColor(badge.info.main, 0.2)}`,
      };
    case 'status-active':
    case 'verified-yes':
      return {
        ...baseStyles,
        backgroundColor: badge.success.vibrant,
        color: badge.success.contrastText,
        border: `1px solid ${alphaColor(badge.success.main, 0.2)}`,
      };
    case 'status-inactive':
      return {
        ...baseStyles,
        backgroundColor: badge.error.vibrant,
        color: badge.error.contrastText,
        border: `1px solid ${alphaColor(badge.error.main, 0.2)}`,
      };
    case 'verified-no':
      return {
        ...baseStyles,
        backgroundColor: badge.warning.vibrant,
        color: badge.warning.contrastText,
        border: `1px solid ${alphaColor(badge.warning.main, 0.2)}`,
      };
    case 'custom-info':
    case 'system-yes':
      return {
        ...baseStyles,
        backgroundColor: badge.info.main,
        color: badge.info.contrastText,
        border: `1px solid ${alphaColor(badge.info.main, 0.2)}`,
      };
    case 'custom-success':
      return {
        ...baseStyles,
        backgroundColor: badge.success.vibrant,
        color: badge.success.contrastText,
        border: `1px solid ${alphaColor(badge.success.main, 0.2)}`,
      };
    case 'custom-warning':
      return {
        ...baseStyles,
        backgroundColor: badge.warning.vibrant,
        color: badge.warning.contrastText,
        border: `1px solid ${alphaColor(badge.warning.main, 0.2)}`,
      };
    case 'custom-error':
      return {
        ...baseStyles,
        backgroundColor: badge.error.vibrant,
        color: badge.error.contrastText,
        border: `1px solid ${alphaColor(badge.error.main, 0.2)}`,
      };
    case 'custom-primary':
      return {
        ...baseStyles,
        backgroundColor: badge.accent.vibrant,
        color: badge.accent.contrastText,
        border: `1px solid ${alphaColor(badge.accent.main, 0.2)}`,
      };
    default:
      return baseStyles;
  }
};

export const CorporateBadge: React.FC<CorporateBadgeProps> = ({
  variant,
  type,
  showIcon = true,
  shadow = false,
  icon,
  label,
  sx,
  ...props
}) => {
  const theme = useTheme();
  let badgeType: BadgeType | undefined = type;

  if (!badgeType && variant) {
    const labelStr = String(label || '').toLowerCase();
    if (variant === 'role') {
      badgeType = labelStr.includes('super')
        ? 'role-super_admin'
        : labelStr.includes('admin')
          ? 'role-admin'
          : 'role-user';
    } else if (variant === 'status') {
      badgeType = labelStr.includes('activo') || labelStr.includes('active') ? 'status-active' : 'status-inactive';
    } else if (variant === 'verified') {
      badgeType = labelStr.includes('sí') || labelStr.includes('yes') ? 'verified-yes' : 'verified-no';
    }
  }

  const badgeIcon = icon !== undefined ? icon : showIcon && badgeType ? getIconForType(badgeType) : undefined;
  const badgeStyles = badgeType
    ? getStylesForType(badgeType, theme, shadow)
    : {
        fontWeight: typography.fontWeight.medium,
        fontSize: typography.fontSize.small,
        height: control.heightDense,
        borderRadius: `${control.radius}px`,
      };

  return (
    <Chip
      {...props}
      icon={badgeIcon}
      label={label}
      size="small"
      variant="filled"
      sx={{
        ...badgeStyles,
        background: badgeStyles.backgroundColor,
        '& .MuiChip-label': { color: badgeStyles.color },
        '& .MuiChip-icon': { color: badgeStyles.color },
        ...sx,
      }}
    />
  );
};
