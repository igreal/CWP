---
id: MCP-RAG
tipo: mcp
nombre: Base de conocimiento
version: 1.0.0
estado: borrador
origen: "Propio"
agentes_autorizados: [DW-00, DW-01, DW-02, DW-03, DW-04, DW-05, DW-06, DW-08, DW-09, DW-10, DW-12, DW-13, DW-14, DW-16, DW-17]
requiere_aprobacion: no
---

# MCP-RAG · Base de conocimiento

## Propósito
Búsqueda sobre guías, normativa, puntos, especies, centros, SOPs, plantillas y glosario multilingüe.

## Origen e implementación
- **Origen**: Propio
- **Implementación sugerida**: pgvector + servicio de embeddings separado.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `kb.buscar` | Búsqueda híbrida con filtros | No |
| `kb.indexar_borrador` | Indexar borradores | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-00 · Coordinador de Producción
- DW-01 · Estratega de Contenidos y SEO
- DW-02 · Investigador Documentalista
- DW-03 · Redactor Editorial
- DW-04 · Verificador Científico y de Seguridad
- DW-05 · Director de Arte Sintético
- DW-06 · Productor de Vídeo y Animación
- DW-08 · Localización
- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-12 · Directorio de Centros
- DW-13 · Ejecutivo de Cuentas
- DW-14 · Comercial y Partnerships
- DW-16 · Control de Calidad Visual
- DW-17 · Administración y Facturación

## Skills que lo utilizan
[[SK-REDACTAR-COMUNICACION]], [[SK-BRIEFING]], [[SK-VIGILANCIA-ACTUALIDAD]], [[SK-REDACTAR-ARTICULO]], [[SK-FICHA-PUNTO-INMERSION]], [[SK-FICHA-ESPECIE]], SK-GUION-VIDEO, [[SK-COPY-REDES]], [[SK-NEWSLETTER]], SK-VERIFICAR-HECHOS, SK-VERIFICAR-SEGURIDAD-BUCEO, [[SK-REVISION-AMBIENTAL]], [[SK-PROMPT-ESCENA-SUBACUATICA]], [[SK-ILUSTRACION-CIENTIFICA-TECNICA]], [[SK-TRADUCIR-ADAPTAR]], [[SK-EVALUAR-TRANSPARENCIA-IA]], [[SK-REVISION-PUBLICIDAD]], [[SK-QA-MARCA]], [[SK-GESTION-COMUNIDAD]], SK-PROPUESTA-COMERCIAL, [[SK-MEDIA-KIT]]

## Seguridad
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[DW-00-coordinador-produccion]]
- [[DW-01-estratega-contenidos-seo]]
- [[DW-02-investigador-documentalista]]
- [[DW-03-redactor-editorial]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-05-director-arte-sintetico]]
- [[DW-06-productor-video-animacion]]
- [[DW-08-localizacion]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-10-publicacion-comunidad]]
- [[DW-12-directorio-centros]]
- [[DW-13-ejecutivo-cuentas]]
- [[DW-14-comercial-partnerships]]
- [[DW-16-control-calidad-visual]]
- [[DW-17-administracion-facturacion]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-WEB]]
