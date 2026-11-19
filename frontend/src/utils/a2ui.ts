/** A2UI v1.0: utilidades puras del renderer (JSON Pointer y valores dinámicos). */
export type A2uiData = Record<string, unknown>;
export interface A2uiComponent {
  id: string;
  component: string;
  [prop: string]: unknown;
}
export interface A2uiSurfaceSpec {
  version: string;
  surfaceId: string;
  catalogId: string;
  title: string;
  components: A2uiComponent[];
  data: A2uiData;
}

const unescape = (seg: string) => seg.replace(/~1/g, '/').replace(/~0/g, '~');

export function getPointer(data: unknown, pointer: string): unknown {
  if (!pointer) return data;
  let cur: unknown = data;
  for (const seg of pointer.split('/').slice(1).map(unescape)) {
    if (cur == null || typeof cur !== 'object') return undefined;
    cur = (cur as Record<string, unknown>)[seg];
  }
  return cur;
}

/** Devuelve una copia con el valor escrito (crea los objetos intermedios que falten). */
export function setPointer(data: A2uiData, pointer: string, value: unknown): A2uiData {
  const segs = pointer.split('/').slice(1).map(unescape);
  if (!segs.length) return data;
  const root: A2uiData = structuredClone(data ?? {});
  let cur: Record<string, unknown> = root;
  segs.slice(0, -1).forEach((seg) => {
    const next = cur[seg];
    if (next == null || typeof next !== 'object') cur[seg] = {};
    cur = cur[seg] as Record<string, unknown>;
  });
  cur[segs[segs.length - 1]] = value;
  return root;
}

export function isBinding(v: unknown): v is { '@path': string } {
  return !!v && typeof v === 'object' && typeof (v as { '@path'?: unknown })['@path'] === 'string';
}

/** Literal o {"@path"} → valor; los objetos (context de una acción) se resuelven en profundidad. */
export function resolveValue(v: unknown, data: A2uiData): unknown {
  if (isBinding(v)) return getPointer(data, v['@path']);
  if (Array.isArray(v)) return v.map((x) => resolveValue(x, data));
  if (v && typeof v === 'object') {
    return Object.fromEntries(Object.entries(v as Record<string, unknown>).map(([k, x]) => [k, resolveValue(x, data)]));
  }
  return v;
}

export function asText(v: unknown): string {
  if (v == null) return '';
  return typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' ? String(v) : JSON.stringify(v);
}

/** «# Título» → nivel 1..6 y texto; sin almohadillas, nivel 0. */
export function headingOf(text: string): { level: number; text: string } {
  const m = /^(#{1,6})\s+(.*)$/s.exec(text);
  return m ? { level: m[1].length, text: m[2] } : { level: 0, text };
}
