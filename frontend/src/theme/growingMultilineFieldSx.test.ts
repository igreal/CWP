import { describe, expect, it } from 'vitest';
import { growingMultilineFieldSx } from './interactiveControls';

describe('growingMultilineFieldSx', () => {
  it('anula la altura fija del OutlinedInput y activa scroll interno', () => {
    const sx = growingMultilineFieldSx(18);
    const root = sx['& .MuiOutlinedInput-root'];
    const input = sx['& .MuiOutlinedInput-input, & .MuiOutlinedInput-inputMultiline'];
    expect(root.overflow).toBe('hidden');
    expect(root.height).toBe('auto !important');
    expect(root.maxHeight).toBe('none !important');
    expect(input.overflowY).toBe('auto !important');
    expect(input.maxHeight).toBe('18rem');
  });
});
