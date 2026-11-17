---
id: SK-RESPONDER-CONSULTA-MEDICA
tipo: skill
nombre: Responder consulta médica
categoria: Farmacovigilancia
version: 1.0.0
estado: demo
riesgo: alto
usada_por:
- DW-13
mcp_requeridos:
- MCP-AEMPS
mcp_opcionales: []
---

# SK-RESPONDER-CONSULTA-MEDICA · Responder consulta médica

## Descripción
Respuesta basada en ficha técnica autorizada.

## Cuándo usarla
Cuando un agente autorizado (DW-13) lo necesite.

## Procedimiento
1. Identificar medicamento y pregunta.
2. Buscar en ficha técnica y prospecto.
3. Redactar respuesta con referencia.
4. Detectar posibles reacciones adversas.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Alto

## Notas relacionadas
- [[DW-13-informacion-medica]]
- [[SK-ALERTA-DESABASTECIMIENTO]]
- [[SK-ANALISIS-PRECIOS-REFERENCIA]]
- [[SK-CRIBADO-LITERATURA]]
- [[SK-TRIAJE-ICSR]]
- [[MCP-AEMPS]]
