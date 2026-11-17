---
id: SK-ANALIZAR-PLIEGO
tipo: skill
nombre: Analizar pliego
categoria: Comercial
version: 1.0.0
estado: demo
riesgo: medio
usada_por:
- DW-11
mcp_requeridos:
- MCP-LICITACIONES
mcp_opcionales: []
---

# SK-ANALIZAR-PLIEGO · Analizar pliego

## Descripción
Extrae requisitos, lotes y criterios de un pliego.

## Cuándo usarla
Cuando un agente autorizado (DW-11) lo necesite.

## Procedimiento
1. Descargar pliegos.
2. Extraer lotes, criterios y plazos.
3. Cruzar con cartera.
4. Recomendar ir / no ir.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Medio

## Notas relacionadas
- [[DW-11-licitaciones-hospitalarias]]
- [[SK-ANALISIS-PRECIOS-REFERENCIA]]
- [[SK-CODIFICAR-MEDDRA]]
- [[SK-PREPARAR-OFERTA]]
- [[SK-RESUMEN-EJECUTIVO]]
- [[MCP-LICITACIONES]]
