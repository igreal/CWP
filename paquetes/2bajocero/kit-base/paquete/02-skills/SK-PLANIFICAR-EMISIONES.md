---
id: SK-PLANIFICAR-EMISIONES
tipo: skill
nombre: Planificar fecha, hora y canales
categoria: Planificación
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: [MCP-INVESTIGACION]
---

# SK-PLANIFICAR-EMISIONES · Planificar fecha, hora y canales

## Descripción
Asigna fecha y hora a cada pieza y crea sus emisiones en el Calendario.

## Cuándo usarla
A diario y cuando llegan ideas o compromisos.

## Entradas
- Piezas Pendiente
- Compromisos aprobados
- KB-CANALES
- Conclusiones

## Procedimiento
1. Calcular huecos de los próximos 14 días (1 pieza nueva al día).
2. Priorizar: compromiso con fecha > Alta > temporada > resto, alternando pilares.
3. Fecha/hora del artículo con ≥ 48 h (72 h si hay verificación).
4. Crear las emisiones (registro_guardar(tipo="emision", clave="<código>-<canal>")) según la secuencia de KB-CANALES.
5. Marcar Planificado y arrancar la producción (DW-08 o DW-03).

## Salidas
- Pieza en Planificado (guion) y sus emisiones

## Validaciones y guardarraíles
- No dos emisiones del mismo canal con < 3 h.
- Compromisos solo si están Aprobados por una persona.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-INVESTIGACION`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INTEGRAR-COMPROMISOS|SK-INTEGRAR-COMPROMISOS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/05-procedimientos/SOP-03-planificacion|SOP-03-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PLANIFICAR-EMISIONES|SK-PLANIFICAR-EMISIONES]]
