---
id: SK-ALERTA-DESABASTECIMIENTO
tipo: skill
nombre: Alerta de desabastecimiento
categoria: Operaciones
version: 1.0.0
estado: demo
riesgo: alto
usada_por:
- DW-10
mcp_requeridos:
- MCP-ERP
- MCP-AEMPS
mcp_opcionales: []
---

# SK-ALERTA-DESABASTECIMIENTO · Alerta de desabastecimiento

## Descripción
Detecta riesgo de rotura y prepara la comunicación.

## Cuándo usarla
Cuando un agente autorizado (DW-10) lo necesite.

## Procedimiento
1. Calcular cobertura por referencia.
2. Detectar cobertura inferior a umbral.
3. Proponer medidas y borrador de comunicación.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Alto
