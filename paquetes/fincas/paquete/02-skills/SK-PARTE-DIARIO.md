---
id: SK-PARTE-DIARIO
tipo: skill
nombre: Parte diario y semanal de operaciones
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL, MCP-CONTAPLUS]
---

# SK-PARTE-DIARIO · Parte diario y semanal de operaciones

## Descripción
Resume el estado del despacho: correo pendiente, incidencias, juntas, vencimientos, morosidad y lotes contables.

## Cuándo usarla
Cada día laborable a primera hora y los lunes (versión semanal con KPIs).

## Entradas
- Registro maestro
- Gmail
- Lotes de ContaPlus

## Procedimiento
1. Contar el correo sin tratar (`gmail_buscar` «in:inbox -label:CWP/tratado»).
2. Consultar Incidencias, Juntas, Calendario y Morosidad (`sheets_consultar`).
3. Consultar lotes pendientes (`contaplus_lotes`).
4. Clasificar en Urgente hoy · Vence esta semana · Bloqueado · Números.
5. En la versión semanal, calcular los KPIs de `KB-KPIS` disponibles.

## Salidas
- Parte en Markdown con responsable y siguiente paso por línea

## Validaciones y guardarraíles
- Cada línea con comunidad y expediente.
- Nada de datos personales de propietarios en el parte (solo propiedad).
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-CONTAPLUS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto en terceros.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[paquetes/fincas/paquete/01-agentes/DW-00-coordinador-operaciones|DW-00-coordinador-operaciones]]
- [[SK-HOMOLOGAR-PROVEEDOR]]
- [[SK-PRIORIZAR-TRABAJO]]
- [[SK-REGISTRAR-INCIDENCIA]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
