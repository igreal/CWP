---
id: MCP-WEB
tipo: mcp
nombre: Investigación web
version: 1.0.0
estado: borrador
origen: "Existente (búsqueda + lector)"
agentes_autorizados: [DW-01, DW-02, DW-04, DW-09, DW-12, DW-14]
requiere_aprobacion: no
---

# MCP-WEB · Investigación web

## Propósito
Búsqueda y lectura de páginas para investigación y verificación.

## Origen e implementación
- **Origen**: Existente (búsqueda + lector)
- **Implementación sugerida**: Con respeto a robots.txt y registro de fuentes.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `buscar` | Búsqueda | No |
| `leer` | Lectura de página | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-01 · Estratega de Contenidos y SEO
- DW-02 · Investigador Documentalista
- DW-04 · Verificador Científico y de Seguridad
- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-12 · Directorio de Centros
- DW-14 · Comercial y Partnerships

## Skills que lo utilizan
[[SK-INVESTIGACION-SEO]], [[SK-VIGILANCIA-ACTUALIDAD]], [[SK-INVESTIGAR-PUNTO-INMERSION]], [[SK-INVESTIGAR-ESPECIE]], [[SK-INVESTIGAR-DESTINO]], SK-VERIFICAR-HECHOS, [[SK-REVISION-DERECHOS]], [[SK-FICHA-CENTRO-BUCEO]]

## Seguridad
- Para resumir y citar; no para copiar [[contenidos]].
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-02-investigador-documentalista]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-12-directorio-centros]]
- [[DW-14-comercial-partnerships]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CMS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
