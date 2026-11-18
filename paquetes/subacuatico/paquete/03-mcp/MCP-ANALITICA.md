---
id: MCP-ANALITICA
tipo: mcp
nombre: Analítica
version: 1.0.0
estado: borrador
origen: "Adaptar (analítica web autoalojada + YouTube Analytics)"
agentes_autorizados: [DW-01, DW-11, DW-14]
requiere_aprobacion: no
---

# MCP-ANALITICA · Analítica

## Propósito
Métricas web y de vídeo agregadas.

## Origen e implementación
- **Origen**: Adaptar (analítica web autoalojada + YouTube Analytics)
- **Implementación sugerida**: API de la herramienta de analítica y de YouTube.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `informes.leer` | Informes agregados | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-01 · Estratega de Contenidos y SEO
- DW-11 · Rendimiento y Paid Media
- DW-14 · Comercial y Partnerships

## Skills que lo utilizan
[[SK-PLAN-EDITORIAL]], SK-INFORME-RENDIMIENTO, [[SK-MEDIA-KIT]]

## Seguridad
- Sin datos personales.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-11-rendimiento-paid-media]]
- [[DW-14-comercial-partnerships]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[MCP-NEWSLETTER]]
- [[MCP-SEO]]
- [[MCP-WEB]]
