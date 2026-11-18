---
id: SK-PREVISION-DEMANDA
tipo: skill
nombre: Previsión de demanda
categoria: Operaciones
version: 1.0.0
estado: demo
riesgo: medio
usada_por:
- DW-10
mcp_requeridos:
- MCP-ERP
mcp_opcionales: []
---

# SK-PREVISION-DEMANDA · Previsión de demanda

## Descripción
Previsión por referencia y canal.

## Cuándo usarla
Cuando un agente autorizado (DW-10) lo necesite.

## Procedimiento
1. Extraer histórico de ventas y licitaciones.
2. Ajustar por estacionalidad y eventos.
3. Comparar con stock y plan.
4. Proponer plan de producción y compras.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Medio

## Notas relacionadas
- [[DW-10-planificacion-de-demanda-y-suministro]]
- [[SK-ALERTA-DESABASTECIMIENTO]]
- [[SK-ANALISIS-PRECIOS-REFERENCIA]]
- [[SK-CODIFICAR-MEDDRA]]
- [[SK-CUALIFICAR-PROVEEDOR]]
- [[MCP-ERP]]
