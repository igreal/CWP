---
id: MCP-DOCS
tipo: mcp
nombre: Google Docs (propuestas y media kit)
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-docs:8112/sse
requiere_aprobacion: no
---

# MCP-DOCS · Google Docs (propuestas y media kit)

## Propósito
Documentos comerciales del departamento en Google Docs: propuestas a marcas, media kit, briefs de contenido patrocinado e informes mensuales.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/docs_server.py` sobre las APIs de Docs y Drive.
- **Endpoint en CWP**: `http://mcp-docs:8112/sse` (servicio `mcp-docs` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `docs_buscar` | Busca documentos de Google Docs por nombre (y opcionalmente dentro de una carpeta o alias de carpeta) | No | read |
| `docs_leer` | Texto de un documento (id, URL o alias), con títulos como «#» y tablas como filas «/ a / b /» | No | read |
| `docs_exportar_pdf` | Exporta un documento a PDF y lo registra como fichero del ciclo o de la conversación | No | read |
| `docs_crear` | Crea un documento nuevo con el contenido dado («#», «##», «###» = títulos; «- » = viñetas) | No | external |
| `docs_desde_plantilla` | Copia una plantilla (alias como «convocatoria», «acta», «certificado_deuda» o id) con el título dado y sustituye cada {{VARIABLE}} por su valor | No | external |
| `docs_anexar` | Añade contenido al final de un documento existente (mismo formato que docs_crear) | No | external |
| `google_preparar_espacio` | Crea (si no existen) la carpeta raíz del despacho en Google Drive, sus subcarpetas, el registro maestro (Sheets) y las plantillas (Docs), y guarda los alias («registro», «plantilla:acta»…) para los agentes | No | external |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Sin borrado ni compartición: los documentos quedan en Drive del departamento y los comparte una persona.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
