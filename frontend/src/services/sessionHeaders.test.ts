import { beforeEach, describe, expect, it } from 'vitest';
import { getCsrfToken, setCsrfToken } from '../utils/csrf';
import {
  clearOAuthTokens,
  getAccessToken,
  getRefreshToken,
  persistSessionFromHeaders,
} from './api';

describe('persistSessionFromHeaders', () => {
  beforeEach(() => {
    clearOAuthTokens();
    setCsrfToken(null);
  });

  it('guarda access, refresh y csrf desde headers', () => {
    persistSessionFromHeaders({
      'x-csrf-token': 'csrf-1',
      'x-access-token': 'access-1',
      'x-refresh-token': 'refresh-1',
    });
    expect(getCsrfToken()).toBe('csrf-1');
    expect(getAccessToken()).toBe('access-1');
    expect(getRefreshToken()).toBe('refresh-1');
  });

  it('no borra el refresh previo si el header no viene', () => {
    persistSessionFromHeaders({
      'x-access-token': 'access-1',
      'x-refresh-token': 'refresh-1',
    });
    persistSessionFromHeaders({ 'x-access-token': 'access-2' });
    expect(getAccessToken()).toBe('access-2');
    expect(getRefreshToken()).toBe('refresh-1');
  });

  it('mantiene el refresh en memoria si sessionStorage no existe', () => {
    persistSessionFromHeaders({
      'x-access-token': 'access-1',
      'x-refresh-token': 'refresh-1',
    });
    expect(getRefreshToken()).toBe('refresh-1');
  });
});
