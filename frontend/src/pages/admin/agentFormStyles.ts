import { SxProps, Theme } from '@mui/material/styles';
import { colors, typography } from '../../theme/designTokens';

/**
 * Textarea de wizard: crece con el contenido y no recorta la primera línea.
 * El scroll lo hace el diálogo (un solo dueño), no el campo.
 */
export const wizardMultilineRootSx = {
  alignItems: 'flex-start',
  overflow: 'hidden',
  height: 'auto !important',
  minHeight: 'unset !important',
  maxHeight: 'none !important',
  paddingTop: '12px',
  paddingBottom: '12px',
  paddingLeft: 0,
  paddingRight: 0,
} as const;

export const wizardMultilineInputSx = {
  padding: '0 14px !important',
  height: 'auto !important',
  minHeight: 'unset !important',
  maxHeight: 'none !important',
  overflow: 'visible !important',
  overflowY: 'visible !important',
  resize: 'none',
  lineHeight: typography.lineHeight.body,
  fontSize: typography.fontSize.body,
  boxSizing: 'border-box',
  display: 'block',
  wordBreak: 'break-word',
} as const;

export const wizardMultilineFieldSx: SxProps<Theme> = {
  width: '100%',
  '& .MuiOutlinedInput-root': {
    ...wizardMultilineRootSx,
    '& .MuiOutlinedInput-input, & .MuiOutlinedInput-inputMultiline': wizardMultilineInputSx,
  },
};

/** Evita que autoFocus deje el textarea a media línea. */
export function keepMultilineVisible(event: { currentTarget: { scrollTop: number } }) {
  event.currentTarget.scrollTop = 0;
}

export function wizardStepperGridSx(stepCount: number) {
  return {
    display: 'grid' as const,
    gridTemplateColumns: `repeat(${stepCount}, minmax(0, 1fr))`,
    columnGap: 0.5,
    position: 'relative' as const,
    zIndex: 1,
  };
}

export function wizardStepConnectorInset(stepCount: number) {
  return `calc(100% / ${stepCount} / 2)`;
}

export const wizardStepLabelSx: SxProps<Theme> = {
  display: { xs: 'none', sm: 'block' },
  mt: 0.75,
  px: 0.25,
  fontSize: typography.fontSize.small,
  lineHeight: 1.3,
  fontWeight: typography.fontWeight.medium,
  textAlign: 'center',
  overflowWrap: 'anywhere',
};

export const wizardCurrentStepSx: SxProps<Theme> = {
  display: { xs: 'block', sm: 'none' },
  mt: 1,
  textAlign: 'center',
  fontSize: typography.fontSize.body,
  fontWeight: typography.fontWeight.semibold,
  color: colors.ink.main,
};
