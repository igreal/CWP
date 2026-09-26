export const GOVERNANCE_READ = 'read';
export const GOVERNANCE_WRITE = 'write';
export const GOVERNANCE_EXTERNAL = 'external';
export const GOVERNANCE_LEGACY = 'legacy';
export const GOVERNANCE_UNCLASSIFIED = '';

/** Valor de <Select>: el vacío nativo lo trata MUI como «sin valor». */
export const GOVERNANCE_SELECT_UNCLASSIFIED = 'unclassified';

export const GOVERNANCE_QUESTION = '¿Puede esto tener efecto fuera de Kiril?';

export const GOVERNANCE_OPTIONS = [
  {
    value: GOVERNANCE_SELECT_UNCLASSIFIED,
    label: 'sin clasificar',
    hint: 'No se ofrece ni se ejecuta hasta clasificarla.',
  },
  {
    value: GOVERNANCE_READ,
    label: 'lectura',
    hint: 'Consulta. La cubre «todas las de lectura».',
  },
  {
    value: GOVERNANCE_WRITE,
    label: 'escritura interna',
    hint: 'Modifica algo dentro de Kiril (p. ej. produce un Excel). Se ejecuta también en modo prueba.',
  },
  {
    value: GOVERNANCE_EXTERNAL,
    label: 'efecto externo',
    hint: `${GOVERNANCE_QUESTION} En modo prueba va en seco.`,
  },
  {
    value: GOVERNANCE_LEGACY,
    label: 'legado',
    hint: 'Oculta al modelo.',
  },
] as const;

export function governanceSelectValue(value: string | null | undefined): string {
  const g = normalizeGovernance(value);
  return g === GOVERNANCE_UNCLASSIFIED ? GOVERNANCE_SELECT_UNCLASSIFIED : g;
}

export function governanceFromSelect(value: string): string {
  return value === GOVERNANCE_SELECT_UNCLASSIFIED ? GOVERNANCE_UNCLASSIFIED : value;
}

export function normalizeGovernance(value: string | null | undefined): string {
  const g = (value || '').trim().toLowerCase();
  if (
    g === GOVERNANCE_READ ||
    g === GOVERNANCE_WRITE ||
    g === GOVERNANCE_EXTERNAL ||
    g === GOVERNANCE_LEGACY
  ) {
    return g;
  }
  return GOVERNANCE_UNCLASSIFIED;
}

export function governanceLabel(value: string | null | undefined): string {
  const g = normalizeGovernance(value);
  if (g === GOVERNANCE_READ) return 'lectura';
  if (g === GOVERNANCE_WRITE) return 'escritura interna';
  if (g === GOVERNANCE_EXTERNAL) return 'efecto externo';
  if (g === GOVERNANCE_LEGACY) return 'legado';
  return 'sin clasificar';
}

export function isUnclassifiedGovernance(value: string | null | undefined): boolean {
  return normalizeGovernance(value) === GOVERNANCE_UNCLASSIFIED;
}

export function isOfferedGovernance(value: string | null | undefined): boolean {
  const g = normalizeGovernance(value);
  return g === GOVERNANCE_READ || g === GOVERNANCE_WRITE || g === GOVERNANCE_EXTERNAL;
}

export function requiresExplicitGrant(value: string | null | undefined): boolean {
  const g = normalizeGovernance(value);
  return g === GOVERNANCE_WRITE || g === GOVERNANCE_EXTERNAL;
}

export function unclassifiedToolCount(tools: Array<{ governance?: string | null }>): number {
  return tools.filter((t) => isUnclassifiedGovernance(t.governance)).length;
}

/** Escritura que solo afecta a ficheros o estado de Kiril. */
const INTERNAL_WRITE_NAME_TOKENS = [
  'excel_escribir',
  'fs_renombrar',
  'renombrar',
  'tubo',
  'stock',
  'generar_fichero',
] as const;

/** Verbos que escriben fuera de Kiril (depósito PRINEX, correo, JIRA). */
const EXTERNAL_NAME_TOKENS = [
  'depositar',
  'crear',
  'actualizar',
  'activar',
  'enviar',
  'responder',
  'reenviar',
  'forward',
  'pagar',
  'marcar',
  'upload',
  'import',
  'upsert',
  'mover',
  'reparar',
  'saldar',
  'eliminar',
  'delete',
  'insert',
  'update',
  'patch',
  'grant',
  'revoke',
  'toggle',
] as const;

/** Consultas del catálogo local (get/list/search y lecturas Excel/FS). */
const READ_NAME_TOKENS = [
  'get_',
  'list_',
  'search_',
  'query_',
  'resolve_',
  'datos_basicos',
  'excel_metadatos',
  'excel_rango',
  'excel_validar',
  'fs_listar',
  'fs_recoger',
  'fs_sanear',
] as const;

function nameHaystack(name: string, description?: string | null): string {
  return `${name} ${description || ''}`.toLowerCase();
}

/**
 * Sugerencia a partir del nombre. No clasifica sola: el usuario confirma el lote.
 * Escritura de depósito/correo → efecto externo. Excel/renombrar → escritura interna.
 * get/list/search del catálogo actual → lectura. El resto queda sin clasificar.
 */
export function suggestToolGovernance(
  name: string,
  description?: string | null,
): typeof GOVERNANCE_READ | typeof GOVERNANCE_WRITE | typeof GOVERNANCE_EXTERNAL | typeof GOVERNANCE_UNCLASSIFIED {
  const haystack = nameHaystack(name, description);
  if (INTERNAL_WRITE_NAME_TOKENS.some((token) => haystack.includes(token))) {
    return GOVERNANCE_WRITE;
  }
  if (EXTERNAL_NAME_TOKENS.some((token) => haystack.includes(token))) {
    return GOVERNANCE_EXTERNAL;
  }
  if (READ_NAME_TOKENS.some((token) => haystack.includes(token))) {
    return GOVERNANCE_READ;
  }
  return GOVERNANCE_UNCLASSIFIED;
}

export function countGovernance(values: string[]): Record<string, number> {
  return values.reduce<Record<string, number>>((acc, value) => {
    const key = normalizeGovernance(value) || GOVERNANCE_SELECT_UNCLASSIFIED;
    acc[key] = (acc[key] || 0) + 1;
    return acc;
  }, {});
}
