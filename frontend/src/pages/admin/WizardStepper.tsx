import CheckIcon from '@mui/icons-material/Check';
import { Box, ButtonBase, Typography } from '@mui/material';
import { visuallyHidden } from '@mui/utils';

import { colors, typography, typeScale } from '../../theme/designTokens';
import {
  wizardCurrentStepSx,
  wizardStepConnectorInset,
  wizardStepperGridSx,
  wizardStepLabelSx,
} from './agentFormStyles';

type StepStatus = 'done' | 'active' | 'todo';

type Props = {
  steps: readonly string[];
  activeStep: number;
  onStepSelect?: (index: number) => void;
};

function stepStatus(index: number, activeStep: number): StepStatus {
  if (index < activeStep) return 'done';
  if (index === activeStep) return 'active';
  return 'todo';
}

export function WizardStepper({ steps, activeStep, onStepSelect }: Props) {
  const count = steps.length;
  const progress = count > 1 ? Math.min(1, Math.max(0, activeStep / (count - 1))) : 0;
  const inset = wizardStepConnectorInset(count);

  return (
    <Box component="nav" aria-label="Pasos de configuración" sx={{ mb: 2.5 }}>
      <Typography component="p" sx={visuallyHidden}>
        Paso {activeStep + 1} de {count}: {steps[activeStep]}
      </Typography>

      <Box sx={{ position: 'relative' }}>
        <Box
          aria-hidden
          sx={{
            position: 'absolute',
            top: 13,
            left: inset,
            right: inset,
            height: 2,
            bgcolor: colors.border.subtle,
            pointerEvents: 'none',
          }}
        >
          <Box
            sx={{
              width: `${progress * 100}%`,
              height: '100%',
              bgcolor: colors.primary.main,
            }}
          />
        </Box>

        <Box sx={wizardStepperGridSx(count)}>
          {steps.map((label, index) => {
            const status = stepStatus(index, activeStep);
            const selectable = index <= activeStep;
            return (
              <ButtonBase
                key={label}
                focusRipple
                disabled={!selectable}
                onClick={() => onStepSelect?.(index)}
                aria-current={status === 'active' ? 'step' : undefined}
                aria-label={`${index + 1}. ${label}`}
                sx={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  minWidth: 0,
                  px: 0.25,
                  py: 0.25,
                  borderRadius: 1,
                  color: labelColor(status),
                  cursor: selectable ? 'pointer' : 'default',
                }}
              >
                <Box sx={dotSx(status)}>
                  {status === 'done' ? (
                    <CheckIcon sx={{ fontSize: 14 }} />
                  ) : (
                    <Typography component="span" sx={{ fontSize: typeScale.caption, fontWeight: 700, lineHeight: 1 }}>
                      {index + 1}
                    </Typography>
                  )}
                </Box>
                <Typography component="span" sx={wizardStepLabelSx}>
                  {label}
                </Typography>
              </ButtonBase>
            );
          })}
        </Box>
      </Box>

      <Typography sx={wizardCurrentStepSx}>{steps[activeStep]}</Typography>
    </Box>
  );
}

function labelColor(status: StepStatus) {
  if (status === 'active') return colors.ink.main;
  if (status === 'done') return colors.ink.soft;
  return colors.text.tertiary;
}

function dotSx(status: StepStatus) {
  const active = status === 'active';
  const done = status === 'done';
  return {
    zIndex: 1,
    width: 28,
    height: 28,
    borderRadius: '50%',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
    bgcolor: active || done ? colors.primary.main : colors.background.paper,
    color: active || done ? colors.primary.contrastText : colors.text.secondary,
    border: `1.5px solid ${active || done ? colors.primary.main : colors.border.strong}`,
    outline: active ? `3px solid ${colors.background.cremaHover}` : 'none',
    fontFamily: typography.fontFamily,
  };
}
