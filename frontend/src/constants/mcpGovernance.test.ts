import { describe, expect, it } from 'vitest';
import {
  GOVERNANCE_EXTERNAL,
  GOVERNANCE_READ,
  GOVERNANCE_UNCLASSIFIED,
  GOVERNANCE_WRITE,
  suggestToolGovernance,
} from './mcpGovernance';

describe('suggestToolGovernance', () => {
  it('marca las consultas del catálogo actual como lectura', () => {
    expect(suggestToolGovernance('get_ficha_activo')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('search_activos')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('list_expedientes_sae')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('resolve_asset_id')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('query_bucket_vays')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('datos_basicos_inmueble')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('excel_metadatos')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('excel_rango')).toBe(GOVERNANCE_READ);
    expect(suggestToolGovernance('fs_listar')).toBe(GOVERNANCE_READ);
  });

  it('reserva escritura interna a efectos solo de Kiril', () => {
    expect(suggestToolGovernance('excel_escribir')).toBe(GOVERNANCE_WRITE);
    expect(suggestToolGovernance('fs_renombrar')).toBe(GOVERNANCE_WRITE);
    expect(suggestToolGovernance('aliseda_tubo')).toBe(GOVERNANCE_WRITE);
  });

  it('marca depósito y mutaciones externas como efecto externo', () => {
    expect(suggestToolGovernance('fs_depositar')).toBe(GOVERNANCE_EXTERNAL);
    expect(suggestToolGovernance('enviar_correo')).toBe(GOVERNANCE_EXTERNAL);
  });

  it('no clasifica nombres ambiguos (fail-closed)', () => {
    expect(suggestToolGovernance('intranet_empleados')).toBe(GOVERNANCE_UNCLASSIFIED);
    expect(suggestToolGovernance('tool_desconocida')).toBe(GOVERNANCE_UNCLASSIFIED);
  });
});
