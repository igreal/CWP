---
id: SK-REVISION-DERECHOS
tipo: skill
nombre: Revisión de derechos
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-DAM, MCP-WEB]
mcp_opcionales: []
---

# SK-REVISION-DERECHOS · Revisión de derechos

## Descripción
Verifica licencias y permisos de todos los componentes de una pieza.

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: verifica licencias y permisos de todos los componentes de una pieza.

## Entradas
- Pieza con inventario

## Procedimiento
1. Modelos y LoRAs: licencia comercial.
2. Referencias visuales: origen.
3. Metraje y fotos reales: cesión del autor.
4. Música y voces: licencia/consentimiento.
5. Marcas y productos: autorización.
6. Personas identificables: consentimiento.
7. Textos citados: cita conforme.

## Salidas
- Informe de derechos

## Validaciones y guardarraíles
- Un solo componente sin derechos ⇒ veto.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`
- `MCP-WEB`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-PUBLICIDAD]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[MCP-DAM]]
- [[MCP-WEB]]
