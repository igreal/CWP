export const PRESENTATION_MODES = [
  { value: 'hybrid', label: 'Híbrido (prosa + tarjetas)' },
  { value: 'structured', label: 'Solo tarjetas estructuradas' },
  { value: 'prose', label: 'Solo prosa' },
] as const;

export const PRESENTATION_TOOL_OPTIONS = [
  'get_asset_full_dossier',
  'list_expedientes_sae',
  'get_possession_status',
  'get_asset_general',
  'get_ficha_activo',
  'get_occupancy_reports',
  'get_tenant_contract',
] as const;

export type PresentationTool = (typeof PRESENTATION_TOOL_OPTIONS)[number];

export function normalizePresentationTools(tools?: string[]): PresentationTool[] {
  if (!tools?.length) return [...PRESENTATION_TOOL_OPTIONS];
  return tools.filter((tool): tool is PresentationTool =>
    (PRESENTATION_TOOL_OPTIONS as readonly string[]).includes(tool),
  );
}
