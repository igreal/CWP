/**
 * Axios 1.x convierte FormData a JSON si el Content-Type es application/json
 * (transformRequest + formDataToJSON). FastAPI Form() no ve entonces los
 * campos: el mensaje llega vacío y el backend responde
 * «Escribe un mensaje o adjunta un fichero».
 *
 * Hay que quitar ese header ANTES de transformRequest para que el navegador
 * ponga multipart/form-data con boundary.
 */
export function dropJsonContentTypeForFormData(headers: unknown, data: unknown): void {
  if (typeof FormData === 'undefined' || !(data instanceof FormData) || !headers || typeof headers !== 'object') {
    return;
  }
  const h = headers as {
    delete?: (key: string) => void;
  };
  if (typeof h.delete === 'function') {
    h.delete('Content-Type');
    h.delete('content-type');
    return;
  }
  const rec = headers as Record<string, unknown>;
  delete rec['Content-Type'];
  delete rec['content-type'];
}

export function isSimulatedRunStep(detail?: Record<string, unknown> | null): boolean {
  return detail?.dry_run === true;
}
