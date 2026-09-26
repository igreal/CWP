/**
 * Estilos del diálogo de confirmación (warning): eliminar, salir sin guardar, etc.
 */

import { SxProps, Theme } from '@mui/material/styles';
import { colors, fontSizePx, spacing, typography } from '../../../theme/designTokens';
import { dialogPaperSx } from '../../../theme/surfaceStyles';

const px = fontSizePx;
const fs = typography.fontSize;

export const CONFIRM_DIALOG_CLASS = 'corporate-confirm-dialog';

export function confirmDialogPaperSx(): Record<string, unknown> {
  return {
    ...dialogPaperSx(),
    overflow: 'hidden',
  };
}

export function confirmDialogTitleSx(): SxProps<Theme> {
  return {
    display: 'flex',
    alignItems: 'center',
    gap: 1.5,
    boxSizing: 'border-box',
    width: '100%',
    margin: 0,
    padding: `${spacing.xl}px ${spacing.xxl}px`,
    backgroundColor: colors.warning.light,
    color: colors.warning.dark,
    borderBottom: `1px solid rgba(227, 169, 59, 0.3)`,
    '& .corporate-confirm-dialog__title-text': {
      flex: 1,
      minWidth: 0,
      fontFamily: typography.fontFamilyDisplay,
      fontSize: px(fs.h3),
      fontWeight: typography.fontWeight.bold,
      lineHeight: typography.lineHeight.subheading,
      color: colors.text.primary,
    },
    '& .corporate-confirm-dialog__icon': {
      flexShrink: 0,
      display: 'flex',
      alignItems: 'center',
      color: colors.warning.main,
      fontSize: 28,
    },
  };
}

export function confirmDialogContentSx(): SxProps<Theme> {
  return {
    fontFamily: typography.fontFamily,
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.regular,
    lineHeight: typography.lineHeight.body,
    color: colors.text.primary,
    '& > p:first-of-type': {
      margin: 0,
    },
    '& .corporate-confirm-dialog__critical': {
      marginTop: `${spacing.lg}px`,
    },
  };
}

/** Aviso irreversible / consecuencia crítica bajo el mensaje principal. */
export function confirmDialogCriticalHintSx(): SxProps<Theme> {
  return {
    margin: 0,
    padding: `${spacing.md}px ${spacing.lg}px`,
    borderRadius: `${8}px`,
    backgroundColor: colors.warning.light,
    borderLeft: `3px solid ${colors.warning.main}`,
    fontFamily: typography.fontFamily,
    fontSize: px(fs.body),
    fontWeight: typography.fontWeight.semibold,
    lineHeight: typography.lineHeight.body,
    color: colors.warning.dark,
  };
}
