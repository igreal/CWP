---
id: SK-INTEGRAR-COMPROMISOS
tipo: skill
nombre: Integrar compromisos de marca en el calendario
categoria: Planificación
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: []
---

# SK-INTEGRAR-COMPROMISOS · Integrar compromisos de marca en el calendario

## Descripción
Convierte un compromiso aprobado en una pieza patrocinada planificada.

## Cuándo usarla
Al recibir un mensaje del canal compromisos-marca.

## Entradas
- Compromiso aprobado (registro_listar(tipo="compromiso", estado="Aprobado"))

## Procedimiento
1. Comprobar el estado Aprobado y la fecha límite.
2. Crear o asignar la pieza (tipo patrocinado) con la columna Compromiso de marca.
3. Planificar antes de la fecha límite con margen de revisión.
4. Anotar en Compromisos las piezas asignadas.

## Salidas
- Pieza patrocinada planificada

## Validaciones y guardarraíles
- Divulgación exigida copiada en Notas para DW-03/DW-06.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-COMPROMISOS-MARCA|SK-COMPROMISOS-MARCA]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PLANIFICAR-EMISIONES|SK-PLANIFICAR-EMISIONES]]
- [[MCP-CONTENIDOS]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INTEGRAR-COMPROMISOS|SK-INTEGRAR-COMPROMISOS]]
