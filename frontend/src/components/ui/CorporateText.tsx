/**
 * Componente CorporateText
 * Texto reutilizable con colores corporativos consistentes
 * Aplica automáticamente los colores correctos según el contexto
 */

import React from 'react';
import { Typography, TypographyProps, useTheme } from '@mui/material';

export type TextVariant = 'primary' | 'secondary' | 'disabled' | 'success' | 'error' | 'warning' | 'info';

interface CorporateTextProps extends Omit<TypographyProps, 'color'> {
  /**
   * Variante del texto
   * - 'primary': Texto principal (text.primary)
   * - 'secondary': Texto secundario (text.secondary)
   * - 'disabled': Texto deshabilitado (text.disabled)
   * - 'success': Mensaje de éxito (success.main)
   * - 'error': Mensaje de error (error.main)
   * - 'warning': Advertencia (warning.main)
   * - 'info': Información (secondary.main/accent)
   */
  textVariant?: TextVariant;

  /**
   * Variante de Typography de MUI (body1, body2, caption, etc.)
   */
  variant?: TypographyProps['variant'];

  /**
   * Contenido del texto
   */
  children: React.ReactNode;
}

/**
 * Obtiene el color según la variante del texto
 */
const getTextColor = (
  textVariant: TextVariant,
  theme: any
): string => {
  switch (textVariant) {
    case 'primary':
      return theme.palette.text.primary;
    case 'secondary':
      return theme.palette.text.secondary;
    case 'disabled':
      return theme.palette.text.disabled;
    case 'success':
      return theme.palette.success.main;
    case 'error':
      return theme.palette.error.main;
    case 'warning':
      return theme.palette.warning.main;
    case 'info':
      return theme.palette.primary.main;
    default:
      return theme.palette.text.primary;
  }
};

export const CorporateText: React.FC<CorporateTextProps> = ({
  textVariant = 'primary',
  variant = 'body1',
  children,
  sx,
  ...props
}) => {
  const theme = useTheme();
  const color = getTextColor(textVariant, theme);

  return (
    <Typography
      variant={variant}
      sx={{
        color,
        ...sx,
      }}
      {...props}
    >
      {children}
    </Typography>
  );
};

