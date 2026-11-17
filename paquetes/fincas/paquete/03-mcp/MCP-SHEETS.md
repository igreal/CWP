---
id: MCP-SHEETS
tipo: mcp
nombre: Google Sheets (registro maestro)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-sheets:8111/sse
requiere_aprobacion: no
---

# MCP-SHEETS · Google Sheets (registro maestro)

## Propósito
Registro maestro del despacho en Google Sheets (alias `registro`): comunidades, propietarios, incidencias, proveedores, presupuestos, juntas, morosidad, calendario y comunicaciones.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/sheets_server.py` sobre la API de Sheets y Drive. Las pestañas se tratan como tablas con cabecera en la fila 1.
- **Endpoint en CWP**: `http://mcp-sheets:8111/sse` (servicio `mcp-sheets` del docker-compose).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `sheets_buscar` | Buscar hojas por nombre y ver alias | No | read |
| `sheets_metadatos` | Pestañas, tamaño y cabeceras | No | read |
| `sheets_leer` | Valores de un rango A1 | No | read |
| `sheets_consultar` | Consultar una pestaña como tabla con filtros | No | read |
| `sheets_anexar_fila` | Añadir un registro por nombre de columna | Sí | external |
| `sheets_actualizar_fila` | Actualizar columnas de un registro localizado por su ID | Sí | external |
| `sheets_escribir_rango` | Escribir una matriz en un rango (cuadros de cálculo) | Sí | external |
| `sheets_crear` | Crear una hoja nueva con pestañas y cabeceras | Sí | external |

`read` = lectura (la cubre «todas las de lectura»); `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco).

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Sin tools de borrado de filas ni pestañas.
- `sheets_anexar_fila` rechaza columnas inexistentes; `sheets_actualizar_fila` exige exactamente una coincidencia.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
