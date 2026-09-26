import { describe, expect, it } from 'vitest';
import { ErrorBoundary } from './ErrorBoundary';

describe('ErrorBoundary', () => {
  it('marca hasError al capturar una excepción de render', () => {
    expect(ErrorBoundary.getDerivedStateFromError(new Error('React #31'))).toEqual({
      hasError: true,
    });
  });
});
