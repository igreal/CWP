---
id: SK-MDD-IDENTIFICACION
tipo: skill
nombre: Identificación formal y MDD
categoria: Propuestas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-02]
mcp_requeridos: [MCP-PBC]
mcp_opcionales: [MCP-UTILS, MCP-SHEETS]
---

# SK-MDD-IDENTIFICACION · Identificación formal y MDD

## Descripción
Aplica las medidas de diligencia debida del manual §8: identificación formal, representantes, documentación del Anexo II y nivel de medidas.

## Cuándo usarla
En toda admisión de cliente o interviniente.

## Entradas
- Solicitud y documentación del expediente
- Tipo de cliente (pf, pj, fideicomiso) y si actúa por cuenta de terceros

## Procedimiento
1. `pbc_checklist_documentacion` con tipo, nivel y terceros.
2. Contrastar cada pieza con lo aportado; marcar presente / falta / insuficiente.
3. Indicios de actuar por cuenta ajena → documentación del representado (poderes).
4. Negativa a identificarse → propuesta de abstención y escalado.
5. Nivel de medidas: normales por defecto; reforzadas si riesgo alto/PRP; simplificadas solo si el manual lo permite.

## Salidas
- Expediente de identificación con piezas verificadas y nivel de MDD

## Validaciones y guardarraíles
- Nada se da por identificado sin documento oficial en vigor.
- La ficha de cada pieza queda en el expediente (trazabilidad 10 años).

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Alto: admisión errónea expone a la entidad a BC/FT y a sanción.

## Notas relacionadas
- [[DW-02-admision-mdd]]
- [[SK-CLASIFICAR-RIESGO]]
- [[SK-HOMOLOGACION-TERCEROS]]
- [[SK-TITULAR-REAL]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[05-documentacion]]
