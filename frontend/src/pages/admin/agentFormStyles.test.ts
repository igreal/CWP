import { describe, expect, it } from 'vitest';
import {
  keepMultilineVisible,
  wizardMultilineInputSx,
  wizardMultilineRootSx,
  wizardStepConnectorInset,
  wizardStepperGridSx,
} from './agentFormStyles';

describe('wizardMultilineFieldSx', () => {
  it('anula el scroll interno y el minHeight que recortaba la primera línea', () => {
    expect(wizardMultilineRootSx.minHeight).toBe('unset !important');
    expect(wizardMultilineRootSx.overflow).toBe('hidden');
    expect(wizardMultilineInputSx.overflowY).toBe('visible !important');
    expect(wizardMultilineInputSx.maxHeight).toBe('none !important');
    expect(wizardMultilineInputSx.padding).toBe('0 14px !important');
  });

  it('resetea el scrollTop al enfocar', () => {
    const event = { currentTarget: { scrollTop: 120 } };
    keepMultilineVisible(event);
    expect(event.currentTarget.scrollTop).toBe(0);
  });
});

describe('wizardStepper', () => {
  it('reparte el ancho en columnas iguales para no solapar etiquetas', () => {
    const sx = wizardStepperGridSx(8);
    expect(sx.gridTemplateColumns).toBe('repeat(8, minmax(0, 1fr))');
    expect(wizardStepConnectorInset(8)).toBe('calc(100% / 8 / 2)');
  });
});
