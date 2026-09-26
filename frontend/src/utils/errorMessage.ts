/** Extrae un mensaje de error legible de una respuesta HTTP (Axios) o de un Error. */

type ValidationItem = {
  msg?: unknown;
  loc?: unknown;
};

function formatValidationItem(item: unknown): string {
  if (typeof item === 'string') return item.trim();
  if (!item || typeof item !== 'object') return '';
  const rec = item as ValidationItem;
  const msg = typeof rec.msg === 'string' ? rec.msg.trim() : '';
  const loc = Array.isArray(rec.loc)
    ? rec.loc.filter((p) => p !== 'body' && p !== 'query' && p !== 'path').join('.')
    : '';
  if (msg && loc) return `${loc}: ${msg}`;
  return msg;
}

function extractDetail(err: unknown): unknown {
  if (typeof err !== 'object' || err === null) return undefined;
  const response = (err as { response?: { data?: { detail?: unknown } } }).response;
  return response?.data?.detail;
}

/**
 * Normaliza el `detail` de FastAPI (string o lista de {loc, msg}) a texto
 * para pintar en Alert / estado de error. Nunca devuelve un objeto.
 */
export function errorMessage(err: unknown, fallback = 'Ha ocurrido un error.'): string {
  const detail = extractDetail(err);
  if (typeof detail === 'string' && detail.trim()) return detail.trim();
  if (Array.isArray(detail)) {
    const parts = detail.map(formatValidationItem).filter(Boolean);
    if (parts.length) return parts.join(' · ');
  }
  const stream = streamAbortMessage(err);
  if (stream) return stream;
  if (err instanceof Error && err.message.trim()) return err.message.trim();
  return fallback;
}

/** SSE cortado por proxy, idle del navegador o abort del body. */
export function streamAbortMessage(err: unknown): string | null {
  const name = err instanceof DOMException ? err.name : '';
  const reason = err instanceof DOMException ? err.message : '';
  const text = err instanceof Error ? err.message : String(err ?? '');
  if (reason === 'CHAT_IDLE_TIMEOUT') {
    return (
      'La consulta estuvo demasiado tiempo sin eventos. El ciclo puede seguir en el servidor: ' +
      'pulsa Actualizar. Si queda colgado en «en curso», aborta y lanza otro.'
    );
  }
  if (reason === 'CHAT_MAX_DURATION') {
    return 'El avance superó el tiempo máximo (5 minutos). Pulsa Actualizar; si sigue en curso, aborta y relanza.';
  }
  if (
    name === 'AbortError' ||
    /BodyStreamBuffer was aborted|The user aborted a request|Failed to fetch|network error/i.test(text)
  ) {
    return (
      'Se cortó la conexión del ciclo (tiempo de espera del proxy o del navegador) mientras ' +
      'corría una consulta larga. Pulsa Actualizar: si el ciclo sigue «en curso», espera unos ' +
      'segundos o aborta y relanza.'
    );
  }
  return null;
}
