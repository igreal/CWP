/**
 * Host MCP Apps (SEP-1865, 2026-01-26) sin SDK: utilidades puras para pintar una pantalla
 * `ui://` en un iframe aislado y traducir resultados CWP al formato CallToolResult.
 */
export const MCP_APPS_PROTOCOL_VERSION = '2026-01-26';

const DEFAULT_CSP = [
  "default-src 'none'",
  "script-src 'unsafe-inline'",
  "style-src 'unsafe-inline'",
  'img-src data: https:',
  'font-src data:',
  "connect-src 'none'",
  "frame-src 'none'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join('; ');

type CspMeta = Record<string, string[]> | null | undefined;

const safeOrigins = (list: unknown): string[] =>
  Array.isArray(list) ? list.filter((o): o is string => typeof o === 'string' && /^https:\/\/[\w.-]+(:\d+)?$/.test(o)) : [];

/** CSP restrictiva por defecto; `ui.csp` del recurso solo puede abrir orígenes https concretos. */
export function buildCsp(csp?: CspMeta): string {
  const connect = safeOrigins(csp?.connectDomains);
  const resources = safeOrigins(csp?.resourceDomains);
  let policy = DEFAULT_CSP;
  if (connect.length) policy = policy.replace("connect-src 'none'", `connect-src ${connect.join(' ')}`);
  if (resources.length) {
    policy = policy
      .replace('img-src data: https:', `img-src data: ${resources.join(' ')}`)
      .replace("script-src 'unsafe-inline'", `script-src 'unsafe-inline' ${resources.join(' ')}`)
      .replace("style-src 'unsafe-inline'", `style-src 'unsafe-inline' ${resources.join(' ')}`);
  }
  return policy;
}

/** Inserta la CSP como primer hijo de <head> (o crea uno) para que aplique antes de cualquier script. */
export function buildSrcdoc(html: string, csp?: CspMeta): string {
  const meta = `<meta http-equiv="Content-Security-Policy" content="${buildCsp(csp)}">`;
  if (/<head[^>]*>/i.test(html)) return html.replace(/<head[^>]*>/i, (m) => `${m}${meta}`);
  if (/<html[^>]*>/i.test(html)) return html.replace(/<html[^>]*>/i, (m) => `${m}<head>${meta}</head>`);
  return `<!doctype html><html><head>${meta}</head><body>${html}</body></html>`;
}

/** Resultado CWP ({ok, data|error}) → CallToolResult de MCP. */
export function toCallToolResult(result: Record<string, unknown> | null | undefined) {
  const payload = result ?? {};
  const data = payload.data as Record<string, unknown> | undefined;
  const isError = payload.ok === false || 'error' in payload || (!!data && typeof data === 'object' && data.ok === false);
  return {
    content: [{ type: 'text', text: JSON.stringify(payload) }],
    structuredContent: payload,
    isError,
  };
}

export interface JsonRpcMessage {
  jsonrpc: '2.0';
  id?: number | string;
  method?: string;
  params?: Record<string, unknown>;
  result?: unknown;
  error?: { code: number; message: string };
}

export function isJsonRpc(data: unknown): data is JsonRpcMessage {
  return !!data && typeof data === 'object' && (data as JsonRpcMessage).jsonrpc === '2.0';
}
