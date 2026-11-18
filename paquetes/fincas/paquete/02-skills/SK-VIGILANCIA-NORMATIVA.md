---
id: SK-VIGILANCIA-NORMATIVA
tipo: skill
nombre: Vigilancia normativa
categoria: Cumplimiento
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-08]
mcp_requeridos: []
mcp_opcionales: []
---

# SK-VIGILANCIA-NORMATIVA · Vigilancia normativa

## Descripción
Detecta cambios normativos que afecten a las comunidades y propone actualizar el conocimiento del despacho.

## Cuándo usarla
Mensualmente o ante una consulta que revele un cambio.

## Entradas
- KB-NORMATIVA
- Fuentes oficiales aportadas (BOE, BOCyL, BOCM, ordenanzas)

## Procedimiento
1. Comparar la novedad con el conocimiento vigente.
2. Resumir el cambio, desde cuándo aplica y a quién afecta.
3. Proponer el texto de actualización del KB y las acciones en el calendario.

## Salidas
- Nota de cambio normativo

## Validaciones y guardarraíles
- Sin fuente oficial identificada, no se da por cierto.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- (ninguno)

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto en terceros.

## Notas relacionadas
- [[paquetes/farma-genericos/paquete/02-skills/SK-VIGILANCIA-NORMATIVA|SK-VIGILANCIA-NORMATIVA]]
- [[DW-08-cumplimiento-calendario]]
- [[SK-CALENDARIO-OBLIGACIONES]]
- [[SK-PRIORIZAR-TRABAJO]]
- [[SK-REVISAR-SEGUROS]]
