---
id: SK-GESTION-ALERTAS
tipo: skill
nombre: Gestión y descarte de alertas
categoria: BPO
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-03]
mcp_requeridos: [MCP-PBC, MCP-SHEETS]
---

# SK-GESTION-ALERTAS · Gestión y descarte de alertas

## Descripción
Analiza cada alerta de screening y propone su descarte o confirmación con evidencia.

## Cuándo usarla
Tras cada cribado con coincidencias y en la revisión diaria de alertas abiertas.

## Entradas
- Coincidencias de `pbc_cribar_listas`
- Datos de contraste del interviniente y del listado

## Procedimiento
1. Comparar: nombre completo vs coincidencia parcial, fecha de nacimiento, nacionalidad, tipología de lista, rol.
2. Falso positivo solo con evidencia documental (identidad distinta demostrable).
3. Dudoso → tratar como positivo hasta análisis humano.
4. Registrar decisión propuesta, evidencias y analista en «Alertas».
5. Escalar positivo/dudoso a DW-05 y HUM-08; el cierre efectivo lo firma una persona.

## Salidas
- Alerta con propuesta documentada (descarte / confirmación)

## Validaciones y guardarraíles
- Prohibido descartar por volumen o prisa: una a una y con evidencia.
- Revisión por muestreo humana de los descartes.

## MCP requeridos
- `MCP-PBC`, `MCP-SHEETS`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[DW-03-screening-alertas]]
- [[SK-HOMOLOGACION-TERCEROS]]
- [[SK-SCREENING-LISTAS]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[06-listas-screening]]
- [[SOP-03-screening-y-alertas]]
