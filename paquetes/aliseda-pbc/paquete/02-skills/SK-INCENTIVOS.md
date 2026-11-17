---
id: SK-INCENTIVOS
tipo: skill
nombre: Análisis de entregas de incentivos
categoria: BPO
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-06]
mcp_requeridos: [MCP-PBC]
---

# SK-INCENTIVOS · Análisis de entregas de incentivos

## Descripción
Analiza cada operación de incentivo: beneficiario, relación con la gestión, medio de pago y tipologías de la línea.

## Cuándo usarla
En lotes de incentivos o propuestas individuales.

## Entradas
- Lote o propuesta de incentivos con beneficiarios e importes

## Procedimiento
1. Comprobar beneficiario = quien realizó la gestión; discrepancia → señal.
2. `pbc_medio_pago` del cobro; instrumento no admitido → rechazo propuesto.
3. `pbc_tipologias` linea=incentivos y `pbc_scoring_riesgo`.
4. Registrar cada operación (`pbc_registro`: linea=incentivos, con/sin incentivo).

## Salidas
- Dictamen por incentivo con registro

## Validaciones y guardarraíles
- El incentivo nunca se ejecuta sin aprobación humana.

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Medio.

## Notas relacionadas
- [[DW-04-analisis-propuestas]]
- [[DW-06-homologacion-terceros]]
- [[SK-ANALIZAR-PROPUESTA]]
- [[SK-GESTION-ALERTAS]]
- [[SK-HOMOLOGACION-TERCEROS]]
- [[MCP-PBC]]
