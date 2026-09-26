let csrfToken: string | null = null;

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

/**
 * OJO: en el despliegue actual esto devuelve siempre null. La cookie `csrf_token`
 * se emite con httponly=false (auth.py), pero desde el dominio del backend
 * (be-kiril.anticipa.com), y el front vive en kiril.anticipa.com: `document.cookie`
 * no ve cookies de otro host. Verificado en producción el 28/08/2026 —
 * `document.cookie` está vacío.
 *
 * No es un fallback en el que se pueda confiar. El token real llega por el header
 * `X-CSRF-Token` de /auth/login y /auth/refresh, y vive en memoria. Si algún día se
 * quiere el double-submit de verdad, la cookie tendría que emitirse con
 * domain=".anticipa.com".
 */
export function readCsrfFromCookie(): string | null {
  const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export function hydrateCsrfFromCookie(): void {
  const fromCookie = readCsrfFromCookie();
  if (fromCookie) csrfToken = fromCookie;
}

export function addCsrfToHeaders(headers: Record<string, string>, method?: string): void {
  const m = (method || 'get').toUpperCase();
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(m)) {
    const token = getCsrfToken() || readCsrfFromCookie();
    if (token) headers['X-CSRF-Token'] = token;
  }
}
