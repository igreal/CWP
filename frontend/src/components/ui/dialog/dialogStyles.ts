/**
 * Estilos compartidos de diálogos modales — secciones, rejillas y stacks de campos.
 */

import { SxProps, Theme } from '@mui/material/styles';
import {
  colors,
  control,
  dialog as dialogTokens,
  fontSizePx,
  typography,
} from '../../../theme/designTokens';
import { dialogSpacing } from '../../../theme/surfaceStyles';

const px = fontSizePx;

export function dialogSectionsStackSx(): SxProps<Theme> {
  return {
    display: 'flex',
    flexDirection: 'column',
    gap: dialogSpacing.sectionGap,
  };
}

/** Scrollbar usable en el cuerpo de diálogos flex (evita el thumb nativo diminuto). */
export function dialogBodyScrollSx(): SxProps<Theme> {
  return {
    overscrollBehavior: 'contain',
    scrollbarWidth: 'thin',
    scrollbarColor: `${colors.border.strong} transparent`,
    '&::-webkit-scrollbar': {
      width: 8,
      height: 8,
    },
    '&::-webkit-scrollbar-thumb': {
      backgroundColor: colors.border.strong,
      borderRadius: control.radius,
    },
    '&::-webkit-scrollbar-track': {
      backgroundColor: 'transparent',
    },
  };
}

/** Bloque con esquinas redondeadas dentro del contenido de un diálogo (p. ej. Mi Perfil). */
export function dialogPanelPaperSx(): SxProps<Theme> {
  return {
    p: dialogSpacing.sectionGap,
    borderRadius: `${control.radiusPanel}px`,
    boxShadow: 'none',
    bgcolor: 'background.paper',
    height: '100%',
  };
}

export function dialogSectionRootSx(divider: boolean): SxProps<Theme> {
  return {
    ...(divider
      ? {
          pt: dialogSpacing.sectionGap,
          borderTop: '1px solid',
          borderColor: 'divider',
        }
      : {}),
  };
}

export function dialogSectionHeaderSx(): SxProps<Theme> {
  return {
    display: 'flex',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: 2,
    mb: dialogTokens.sectionHeaderBottomPx / 4,
  };
}

export function dialogSectionTitleRowSx(): SxProps<Theme> {
  return {
    minWidth: 0,
    flex: 1,
  };
}

export function dialogSectionTitleSx(): SxProps<Theme> {
  return {
    fontFamily: typography.fontFamily,
    fontSize: px(dialogTokens.sectionTitleSize),
    fontWeight: dialogTokens.sectionTitleFontWeight,
    lineHeight: typography.lineHeight.small,
    color: colors.primary.main,
    letterSpacing: '0.04em',
    textTransform: 'uppercase',
  };
}

export function dialogSectionSubtitleSx(): SxProps<Theme> {
  return {
    fontFamily: typography.fontFamily,
    fontSize: px(dialogTokens.sectionSubtitleSize),
    fontWeight: typography.fontWeight.regular,
    lineHeight: typography.lineHeight.small,
    color: colors.text.secondary,
    mt: 0.5,
  };
}

/** Rejilla de campos: gap suficiente para label + input + helper sin solapes */
export function dialogFormGridSx(): SxProps<Theme> {
  return {
    width: '100%',
    '& > .MuiGrid-item': {
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'stretch',
    },
    '& .MuiFormControl-root': {
      width: '100%',
      marginTop: 0,
      marginBottom: 0,
    },
    '& .MuiFormHelperText-root': {
      flexShrink: 0,
      minHeight: '18px',
    },
  };
}

/** Stack vertical de campos sueltos (sin Grid) */
export function dialogFormStackSx(): SxProps<Theme> {
  return {
    display: 'flex',
    flexDirection: 'column',
    gap: dialogSpacing.formGap,
    width: '100%',
    '& .MuiFormControl-root': {
      width: '100%',
    },
    '& .MuiFormHelperText-root': {
      marginTop: '4px',
    },
  };
}
