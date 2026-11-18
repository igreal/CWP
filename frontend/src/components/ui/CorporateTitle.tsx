/**
 * Componente CorporateTitle
 * Título reutilizable con estilos corporativos consistentes
 * Aplica automáticamente gradientes o colores según la variante
 */

import React from 'react';
import { Typography, TypographyProps, useTheme } from '@mui/material';
import { typography as typographyTokens, page as pageTokens } from '../../theme/designTokens';
import { createGradientTitleStyles } from '../../theme/utils';

export type TitleVariant = 'gradient' | 'primary' | 'accent' | 'editorialSubtle';

interface CorporateTitleProps extends Omit<TypographyProps, 'variant'> {
  /**
   * - 'gradient': Playfair itálica (solo auth / portadas especiales)
   * - 'editorialSubtle': Montserrat con tracking de marca (títulos en app)
   * - 'primary': text.primary estándar
   * - 'accent': color primario rojo
   */
  variant?: TitleVariant;

  /**
   * Nivel del título (h1-h6)
   */
  level?: 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6';

  /**
   * Contenido del título
   */
  children: React.ReactNode;
}

/**
 * Obtiene los estilos según la variante del título
 */
const getTitleStyles = (
  variant: TitleVariant,
  level: CorporateTitleProps['level'],
  theme: any
): React.CSSProperties => {
  const sectionWeight = typographyTokens.fontWeight.semibold;
  const pageTitleWeight = pageTokens.titleFontWeight;

  switch (variant) {
    case 'gradient':
      return createGradientTitleStyles(theme);
    case 'editorialSubtle':
      return {
        fontFamily: typographyTokens.fontFamily,
        color: theme.palette.text.primary,
        fontWeight: level === 'h2' ? pageTitleWeight : sectionWeight,
        letterSpacing: pageTokens.titleLetterSpacing,
      };
    case 'primary':
      return {
        color: theme.palette.text.primary,
        fontWeight: level === 'h2' ? pageTitleWeight : sectionWeight,
        ...(level === 'h2' ? { letterSpacing: pageTokens.titleLetterSpacing } : {}),
      };
    case 'accent':
      return {
        color: theme.palette.primary.main,
        fontWeight: level === 'h2' ? pageTitleWeight : sectionWeight,
      };
    default:
      return {
        color: theme.palette.text.primary,
        fontWeight: level === 'h2' ? pageTitleWeight : sectionWeight,
      };
  }
};

/**
 * Mapea el nivel a la variante de Typography de MUI
 */
const getTypographyVariant = (level: 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6') => {
  return level;
};

export const CorporateTitle: React.FC<CorporateTitleProps> = ({
  variant = 'primary',
  level = 'h4',
  children,
  sx,
  ...props
}) => {
  const theme = useTheme();
  const styles = getTitleStyles(variant, level, theme);

  return (
    <Typography
      variant={getTypographyVariant(level)}
      sx={{
        ...styles,
        ...sx,
      }}
      {...props}
    >
      {children}
    </Typography>
  );
};

