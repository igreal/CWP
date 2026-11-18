import { describe, expect, it } from 'vitest';
import { dataTransferHasFiles, isJunkFileName } from './collectDroppedFiles';

describe('isJunkFileName', () => {
  it('filtra metadatos de sistema', () => {
    expect(isJunkFileName('.DS_Store')).toBe(true);
    expect(isJunkFileName('Thumbs.db')).toBe(true);
    expect(isJunkFileName('desktop.ini')).toBe(true);
    expect(isJunkFileName('._README.md')).toBe(true);
  });

  it('acepta documentos de knowledge', () => {
    expect(isJunkFileName('README.md')).toBe(false);
    expect(isJunkFileName('KN1_procedimiento.md')).toBe(false);
  });
});

describe('dataTransferHasFiles', () => {
  it('detecta el tipo Files', () => {
    expect(dataTransferHasFiles({ types: ['Files'] })).toBe(true);
    expect(dataTransferHasFiles({ types: ['text/plain'] })).toBe(false);
    expect(dataTransferHasFiles(null)).toBe(false);
  });
});
