---
id: SK-VERIFICAR-COHERENCIA-DOSSIER
tipo: skill
nombre: Verificar coherencia del dossier
categoria: Regulatorio
version: 1.0.0
estado: demo
riesgo: medio
usada_por:
- DW-02
mcp_requeridos:
- MCP-RIM
- MCP-DMS
mcp_opcionales: []
---

# SK-VERIFICAR-COHERENCIA-DOSSIER · Verificar coherencia del dossier

## Descripción
Compara ficha técnica, prospecto, etiquetado y módulo 3.

## Cuándo usarla
Cuando un agente autorizado (DW-02) lo necesite.

## Procedimiento
1. Extraer datos clave de cada documento.
2. Comparar composición, especificaciones, conservación y periodo de validez.
3. Listar discrepancias con ubicación exacta.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Medio

## Notas relacionadas
- [[DW-02-redactor-de-dossier-ctd]]
- [[SK-CLASIFICAR-VARIACION]]
- [[SK-CUALIFICAR-PROVEEDOR]]
- [[SK-REDACTAR-MODULO-CTD]]
- [[SK-REDACTAR-SOP]]
- [[MCP-DMS]]
- [[MCP-RIM]]
