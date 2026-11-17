---
id: MCP-DAM
tipo: mcp
nombre: Gestor de activos digitales
version: 1.0.0
estado: borrador
origen: "Adaptar (DAM autoalojado con API REST)"
agentes_autorizados: [DW-02, DW-03, DW-04, DW-05, DW-06, DW-07, DW-09, DW-10, DW-13, DW-15, DW-16]
requiere_aprobacion: no
---

# MCP-DAM · Gestor de activos digitales

## Propósito
Biblioteca de activos con metadatos, licencias, consentimientos, procedencia, colecciones y entregas.

## Origen e implementación
- **Origen**: Adaptar (DAM autoalojado con API REST)
- **Implementación sugerida**: DAM en NAS; campos personalizados para origen, modelo, semilla, especies, lugar, licencia, consentimiento, manifest.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `activos.buscar / leer / crear_candidato` | Activos | No |
| `activos.* (actualizar, estados)` | Gestión (DW-15) | No |
| `referencias.*` | Referencias visuales con licencia | No |
| `licencias.* / consentimientos.*` | Derechos | No |
| `colecciones.*` | Stock | No |
| `entregas.crear` | Paquete de entrega a cliente (solo marcados y aprobados) | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-02 · Investigador Documentalista
- DW-03 · Redactor Editorial
- DW-04 · Verificador Científico y de Seguridad
- DW-05 · Director de Arte Sintético
- DW-06 · Productor de Vídeo y Animación
- DW-07 · Voz y Audio
- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-13 · Ejecutivo de Cuentas
- DW-15 · Gestor de Activos
- DW-16 · Control de Calidad Visual

## Skills que lo utilizan
[[SK-VERIFICAR-ESPECIES]], SK-VERIFICAR-SEGURIDAD-BUCEO, [[SK-GENERAR-IMAGEN]], [[SK-EDICION-IMAGEN]], [[SK-ILUSTRACION-CIENTIFICA-TECNICA]], [[SK-ESQUEMA-PUNTO-INMERSION]], [[SK-PRODUCTO-EN-ESCENA]], [[SK-AVATAR-CONSISTENTE]], [[SK-STORYBOARD]], [[SK-GENERAR-VIDEO]], [[SK-MONTAJE-VIDEO]], [[SK-LOCUCION-SINTETICA]], [[SK-MUSICA-Y-SONIDO]], [[SK-PROCEDENCIA-C2PA]], [[SK-REVISION-DERECHOS]], [[SK-CONSENTIMIENTO-IMAGEN-VOZ]], [[SK-QA-VISUAL-IA]], [[SK-QA-MARCA]], [[SK-PUBLICAR-CMS]], [[SK-PROGRAMAR-REDES]], [[SK-CATALOGAR-ACTIVO]], [[SK-LICENCIAR-STOCK]], [[SK-ONBOARDING-CLIENTE]]

## Seguridad
- Borrado solo humano.
- Entregas y publicación solo de la versión marcada.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[DW-03-redactor-editorial]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-05-director-arte-sintetico]]
- [[DW-06-productor-video-animacion]]
- [[DW-07-voz-audio]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-10-publicacion-comunidad]]
- [[DW-13-ejecutivo-cuentas]]
- [[DW-15-gestor-activos]]
- [[DW-16-control-calidad-visual]]
- [[MCP-COMFYUI]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
