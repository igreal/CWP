---
id: MCP-REDES
tipo: mcp
nombre: Redes sociales
version: 1.0.0
estado: borrador
origen: "Adaptar (planificador autoalojado + APIs oficiales)"
agentes_autorizados: [DW-09, DW-10, DW-11]
requiere_aprobacion: si
---

# MCP-REDES · Redes sociales

## Propósito
Programación, publicación, comentarios, mensajes y métricas en Instagram, Facebook, YouTube, TikTok y LinkedIn.

## Origen e implementación
- **Origen**: Adaptar (planificador autoalojado + APIs oficiales)
- **Implementación sugerida**: Planificador social autoalojado como capa única hacia las APIs.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `programar` | Programar | No |
| `publicar` | Publicar | **Sí** |
| `publicaciones.despublicar` | Retirar | **Sí** |
| `comentarios.* / mensajes.*` | Comunidad | No |
| `metricas.leer` | Métricas | No |
| `etiqueta_ia.activar` | Etiqueta de contenido IA nativa de la plataforma | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-11 · Rendimiento y Paid Media

## Skills que lo utilizan
[[SK-RETIRADA-CONTENIDO]], [[SK-PROGRAMAR-REDES]], [[SK-GESTION-COMUNIDAD]], SK-INFORME-RENDIMIENTO

## Seguridad
- Tokens de acceso en bóveda.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-10-publicacion-comunidad]]
- [[DW-11-rendimiento-paid-media]]
- [[MCP-ADS]]
- [[MCP-CMS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-NEWSLETTER]]
