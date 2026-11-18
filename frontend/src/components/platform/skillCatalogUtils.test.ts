import { describe, expect, it } from 'vitest';
import { SkillBrief } from '../../types/platform';
import { formatSkillPromptPreview, groupSkillsByArea } from './skillCatalogUtils';

function skill(partial: Partial<SkillBrief> & Pick<SkillBrief, 'slug' | 'name'>): SkillBrief {
  return {
    version: 'v1',
    status: 'publicado',
    ...partial,
  };
}

describe('groupSkillsByArea', () => {
  it('agrupa por path y deja sin clasificar las que no tienen área', () => {
    const groups = groupSkillsByArea([
      skill({ slug: 'sk2', name: 'SK2', area_path: 'vays/fase-1/', area_name: 'Fase 1' }),
      skill({ slug: 'suelta', name: 'Suelta' }),
      skill({ slug: 'sk1', name: 'SK1', area_path: 'vays/', area_name: 'VAyS' }),
    ]);
    expect(groups.map((g) => g.path)).toEqual(['sin-clasificar/', 'vays/', 'vays/fase-1/']);
    expect(groups[0].name).toBe('Sin clasificar');
    expect(groups[0].skills.map((s) => s.slug)).toEqual(['suelta']);
    expect(groups[1].skills.map((s) => s.slug)).toEqual(['sk1']);
  });
});

describe('formatSkillPromptPreview', () => {
  it('arma el bloque con flujo y reglas, sin listado de tools', () => {
    const text = formatSkillPromptPreview({
      name: 'SK1',
      summary: 'Entrada',
      description: 'Detalle',
      flujo: ['Leer Anexo1 con excel_rango'],
      reglas: ['No deposites sin reservados_ok'],
      guardrails: ['No inventes IDs'],
      doneWhen: { product_ext: ['.xlsx'], context_keys: ['reservados_ok'] },
    });
    expect(text).toContain('### SK1');
    expect(text).toContain('Leer Anexo1 con excel_rango');
    expect(text).toContain('No deposites sin reservados_ok');
    expect(text).toContain('artefacto producto: .xlsx');
    expect(text).not.toContain('Tools preferidas');
  });
});
