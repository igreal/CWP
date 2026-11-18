---
id: MCP-PBC
tipo: mcp
nombre: Herramientas de dominio PBC/FT
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-pbc:8116/sse
requiere_aprobacion: no
---

# MCP-PBC · Herramientas de dominio PBC/FT

## Propósito
Herramientas propias del área: matriz EBR de clasificación de riesgo, cribado contra listas de sanciones/PRP/jurisdicciones, registro de operaciones analizadas, checklists de diligencia debida (Anexo II), tipologías por línea y control de medios de pago.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/pbc_server.py` (FastMCP, SSE).
- **Datos**: `./datos/pbc` montado en `/data/pbc`: `listas/` (CSV/XLSX de sanciones, terrorismo, PRP, jurisdicciones), `registro.jsonl` (registro), matrices sobrescribibles (`matriz_riesgo.json`, `documentacion.json`, `tipologias.json`, `medios_pago.json`).
- **Endpoint en CWP**: `http://mcp-pbc:8116/sse` (servicio `mcp-pbc` del docker-compose).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `pbc_scoring_riesgo` | Puntúa el riesgo BC/FT con la matriz EBR: puntos, nivel y medidas DD | No | read |
| `pbc_cribar_listas` | Cruza un nombre contra las listas de /data/pbc/listas con similitud | No | read |
| `pbc_checklist_documentacion` | Documentación exigible por tipo de cliente y nivel de riesgo | No | read |
| `pbc_tipologias` | Señales de alerta BC/FT por línea de negocio | No | read |
| `pbc_medio_pago` | Comprueba si un medio de pago es admitido (manual §6.3) | No | read |
| `pbc_registro` | Registro de operaciones: anadir / consultar / estadisticas | Sí | write |

`write` = escritura interna del área (registro); `read` = consulta de matrices y datos.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-M365]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
