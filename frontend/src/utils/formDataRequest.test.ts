import { describe, expect, it } from 'vitest';
import { dropJsonContentTypeForFormData, isSimulatedRunStep } from './formDataRequest';

describe('dropJsonContentTypeForFormData', () => {
  it('quita application/json de un objeto plano para que axios no serialice el FormData', () => {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    const form = new FormData();
    form.append('text', 'quince líneas de corrección');
    dropJsonContentTypeForFormData(headers, form);
    expect(headers['Content-Type']).toBeUndefined();
  });

  it('usa delete() cuando el header es AxiosHeaders', () => {
    const store: Record<string, string> = { 'Content-Type': 'application/json', 'X-CSRF-Token': 'abc' };
    const headers = {
      delete(key: string) {
        delete store[key];
      },
    };
    dropJsonContentTypeForFormData(headers, new FormData());
    expect(store['Content-Type']).toBeUndefined();
    expect(store['X-CSRF-Token']).toBe('abc');
  });

  it('no toca headers si el body no es FormData', () => {
    const headers = { 'Content-Type': 'application/json' };
    dropJsonContentTypeForFormData(headers, JSON.stringify({ text: 'hola' }));
    expect(headers['Content-Type']).toBe('application/json');
  });
});

describe('isSimulatedRunStep', () => {
  it('marca solo los pasos cuya tool se simuló', () => {
    expect(isSimulatedRunStep({ tool: 'depositar_tubo', dry_run: true })).toBe(true);
    expect(isSimulatedRunStep({ tool: 'consultar_prinex' })).toBe(false);
    expect(isSimulatedRunStep(null)).toBe(false);
    expect(isSimulatedRunStep(undefined)).toBe(false);
  });
});
