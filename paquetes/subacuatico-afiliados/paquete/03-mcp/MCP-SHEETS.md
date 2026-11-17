---
id: MCP-SHEETS
tipo: mcp
nombre: Google Sheets (BacklogSubacuatico)
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-sheets:8111/sse
requiere_aprobacion: no
---

# MCP-SHEETS · Google Sheets (BacklogSubacuatico)

## Propósito
Backlog editorial y calendario de Subacuático en la hoja BacklogSubacuatico (alias «backlog»): ideas, estados, planificación, compromisos de marca, métricas y conclusiones.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/sheets_server.py` sobre las APIs de Sheets y Drive (OAuth de la cuenta de Google de Subacuático, `./cwp-mac.sh google-autorizar`). Las pestañas se tratan como tablas con cabecera en la fila 1. La hoja la prepara `./cwp-mac.sh subacuatico-preparar` (ver `KB-BACKLOG`).
- **Endpoint en CWP**: `http://mcp-sheets:8111/sse` (servicio `mcp-sheets` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `sheets_buscar` | Busca hojas de cálculo de Google Drive por nombre | No | read |
| `sheets_metadatos` | Pestañas de la hoja con su tamaño y su cabecera (fila 1) | No | read |
| `sheets_leer` | Valores literales de un rango A1 (p. ej. «Comunidades!A1:H50» o «Comunidades») | No | read |
| `sheets_consultar` | Consulta una pestaña como tabla | No | read |
| `sheets_anexar_fila` | Añade un registro al final de la pestaña | No | external |
| `sheets_actualizar_fila` | Actualiza las columnas indicadas del registro cuya clave coincide (p. ej. clave_columna «ID», clave_valor «INC-2026-0042») | No | external |
| `sheets_escribir_rango` | Escribe una matriz de valores ([[...],[...]]) en un rango A1 | No | external |
| `sheets_crear` | Crea una hoja nueva | No | external |

`read` = lectura · `write` = produce ficheros o registros internos de Subacuático · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Sin tools de borrado de filas ni de pestañas.
- Las filas se localizan por su ID (`SUB-AAAA-nnnn`); `sheets_actualizar_fila` falla si hay 0 o más de una coincidencia.
- Los agentes escriben `hoja="backlog"` (alias), nunca ids sueltos.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
