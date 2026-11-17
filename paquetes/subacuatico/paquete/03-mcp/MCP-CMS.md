---
id: MCP-CMS
tipo: mcp
nombre: CMS subacuatico.com
version: 1.0.0
estado: borrador
origen: "Adaptar (API REST del CMS)"
agentes_autorizados: [DW-01, DW-03, DW-08, DW-09, DW-10, DW-12]
requiere_aprobacion: si
---

# MCP-CMS · CMS [[subacuatico]].com

## Propósito
Contenidos del medio, directorio de centros, comentarios y reseñas.

## Origen e implementación
- **Origen**: Adaptar (API REST del CMS)
- **Implementación sugerida**: Usuario técnico por agente con rol mínimo.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `contenidos.leer` | Inventario | No |
| `borradores.crear / crear_traduccion` | Borradores | No |
| `publicar` | Publicar pieza aprobada | **Sí** |
| `publicaciones.despublicar` | Retirada | **Sí** |
| `directorio.*` | Fichas de centros | No |
| `comentarios.* / resenas.moderar` | Comunidad | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-01 · Estratega de Contenidos y SEO
- DW-03 · Redactor Editorial
- DW-08 · Localización
- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-12 · Directorio de Centros

## Skills que lo utilizan
[[SK-PLAN-EDITORIAL]], [[SK-REDACTAR-ARTICULO]], SK-SEO-ONPAGE, [[SK-RETIRADA-CONTENIDO]], [[SK-PUBLICAR-CMS]], [[SK-GESTION-COMUNIDAD]], [[SK-FICHA-CENTRO-BUCEO]], [[SK-MODERAR-RESENAS]]

## Seguridad
- `publicar` exige token de la aprobación de la pieza (en N2, token emitido por la regla de plantilla aprobada).
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-03-redactor-editorial]]
- [[DW-08-localizacion]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-10-publicacion-comunidad]]
- [[DW-12-directorio-centros]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-WEB]]
