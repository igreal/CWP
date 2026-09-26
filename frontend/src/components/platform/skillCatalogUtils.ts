import { SkillBrief, SkillDoneWhen } from '../../types/platform';

export type SkillAreaGroup = {
  path: string;
  name: string;
  skills: SkillBrief[];
};

export function groupSkillsByArea(skills: SkillBrief[]): SkillAreaGroup[] {
  const map = new Map<string, SkillAreaGroup>();
  for (const skill of skills) {
    const path = skill.area_path || 'sin-clasificar/';
    const name = skill.area_name || 'Sin clasificar';
    const existing = map.get(path);
    if (existing) existing.skills.push(skill);
    else map.set(path, { path, name, skills: [skill] });
  }
  return [...map.values()].sort((a, b) => a.path.localeCompare(b.path, 'es'));
}

export function formatDoneWhenLines(doneWhen?: SkillDoneWhen | null): string[] {
  const lines: string[] = [];
  const exts = doneWhen?.product_ext?.filter(Boolean) ?? [];
  const keys = doneWhen?.context_keys?.filter(Boolean) ?? [];
  if (exts.length) lines.push('artefacto producto: ' + exts.join(', '));
  if (keys.length) lines.push('claves de contexto: ' + keys.join(', '));
  return lines;
}

export function formatSkillPromptPreview(input: {
  name: string;
  summary?: string | null;
  description?: string | null;
  flujo: string[];
  reglas: string[];
  guardrails: string[];
  doneWhen?: SkillDoneWhen | null;
}): string {
  const parts: string[] = [`### ${input.name.trim() || 'Sin nombre'}`];
  if (input.summary?.trim()) parts.push(input.summary.trim());
  if (input.description?.trim() && input.description.trim() !== input.summary?.trim()) {
    parts.push(input.description.trim());
  }
  if (input.flujo.length) {
    parts.push('Flujo:\n' + input.flujo.map((s) => `  - ${s}`).join('\n'));
  }
  if (input.reglas.length) {
    parts.push('Reglas:\n' + input.reglas.map((s) => `  - ${s}`).join('\n'));
  }
  const doneLines = formatDoneWhenLines(input.doneWhen);
  if (doneLines.length) {
    parts.push('Cierre de esta fase (el motor lo verifica):\n' + doneLines.map((s) => `  - ${s}`).join('\n'));
  }
  if (input.guardrails.length) {
    parts.push('Guardarraíles:\n' + input.guardrails.map((s) => `  - ${s}`).join('\n'));
  }
  return parts.join('\n\n');
}
