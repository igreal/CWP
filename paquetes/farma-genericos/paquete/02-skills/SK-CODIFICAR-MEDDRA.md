---
id: SK-CODIFICAR-MEDDRA
tipo: skill
nombre: Codificar MedDRA
categoria: Farmacovigilancia
version: 1.0.0
estado: demo
riesgo: medio
usada_por:
- DW-08
mcp_requeridos:
- MCP-SAFETY
mcp_opcionales: []
---

# SK-CODIFICAR-MEDDRA · Codificar MedDRA

## Descripción
Propone la codificación MedDRA de términos notificados.

## Cuándo usarla
Cuando un agente autorizado (DW-08) lo necesite.

## Procedimiento
1. Extraer términos literales.
2. Proponer LLT y PT.
3. Señalar ambigüedades para revisión.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Medio

## Notas relacionadas
- [[DW-08-recepcion-de-casos-de-farmacovigilancia]]
- [[SK-CRIBADO-LITERATURA]]
- [[SK-PREVISION-DEMANDA]]
- [[SK-TENDENCIAS-ESTABILIDAD]]
- [[SK-TRIAJE-ICSR]]
- [[MCP-SAFETY]]
