---
id: MCP-DOCS
tipo: mcp
nombre: Google Docs (documentos y plantillas)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-docs:8112/sse
requiere_aprobacion: no
---

# MCP-DOCS · Google Docs (documentos y plantillas)

## Propósito
Documentos del despacho en Google Docs: convocatorias, actas, certificados, requerimientos, comunicados e informes, generados desde plantillas con variables {{VARIABLE}}.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/docs_server.py` sobre las APIs de Docs y Drive. Plantillas creadas por `google-preparar` (alias `plantilla:*`).
- **Endpoint en CWP**: `http://mcp-docs:8112/sse` (servicio `mcp-docs` del docker-compose).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `docs_buscar` | Buscar documentos y ver alias de plantillas | No | read |
| `docs_leer` | Leer el texto de un documento y sus variables | No | read |
| `docs_exportar_pdf` | Exportar a PDF como fichero del ciclo | No | read |
| `docs_crear` | Crear un documento con texto (títulos y viñetas) | Sí | external |
| `docs_desde_plantilla` | Copiar una plantilla y rellenar variables; informa de las pendientes | Sí | external |
| `docs_anexar` | Añadir texto al final de un documento | Sí | external |
| `google_preparar_espacio` | Crear carpetas, registro maestro y plantillas del despacho (idempotente); lo usa la consola al conectar Google | Sí | external |

`read` = lectura (la cubre «todas las de lectura»); `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco).

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Sin tools de borrado ni de compartición: los documentos quedan en la carpeta del despacho.
- Un documento con variables sin rellenar no está listo (`listo: false`).
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
