---
id: SK-EXAMEN-ESPECIAL
tipo: skill
nombre: Examen especial de operativas
categoria: Control interno
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-PBC, MCP-DOCS]
mcp_opcionales: [MCP-UTILS, MCP-M365, MCP-GMAIL]
---

# SK-EXAMEN-ESPECIAL · Examen especial de operativas

## Descripción
Examen centralizado (manual §11) de una operativa sospechosa: hechos, indicios, datos adicionales, valoración y propuesta de trámite al OCI.

## Cuándo usarla
Por apertura de HUM-04 tras detección (área, empleados, screening, requerimiento SEPBLAC/autoridad).

## Entradas
- Expediente, operaciones vinculadas, screening, comunicaciones internas, fuentes autorizadas

## Procedimiento
1. Reunir todo lo relacionado: registro, documentación, comunicaciones, cribado, riesgo.
2. Identificar indicios por tipología y valorarlos (racionalidad de la sospecha).
3. Listar datos adicionales necesarios y proponer el cauce de obtención autorizado.
4. Valoración y propuesta: archivo · medidas reforzadas · comunicación por indicios · abstención.
5. Informe con plantilla «informe_examen_especial» para HUM-04.
6. Registrar el hito (apertura, informe, decisión) en «Examenes».

## Salidas
- Informe de examen con propuesta de trámite

## Validaciones y guardarraíles
- SECRETO: nada del examen sale del equipo autorizado (HUM-04, HUM-02, OCI).
- La comunicación por indicios la firma el Representante; la abstención la decide una persona.
- Todo queda documentado y conservado 10 años.

## MCP requeridos
- `MCP-PBC`, `MCP-DOCS`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[DW-05-examenes-especiales]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[MCP-M365]]
- [[MCP-PBC]]
- [[MCP-UTILS]]
- [[02-manual-pbc]]
- [[SOP-04-examen-especial]]
- [[paquetes/aliseda-pbc/paquete/06-plantillas/plantillas|plantillas]]
