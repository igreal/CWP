---
id: MCP-SEO
tipo: mcp
nombre: SEO
version: 1.0.0
estado: borrador
origen: "Adaptar (Google Search Console API + proveedor de datos de palabras clave ⚠ decidir)"
agentes_autorizados: [DW-01, DW-11]
requiere_aprobacion: no
---

# MCP-SEO · SEO

## Propósito
Datos de búsqueda y posicionamiento.

## Origen e implementación
- **Origen**: Adaptar (Google Search Console API + proveedor de datos de palabras clave ⚠ decidir)
- **Implementación sugerida**: Conector con caché.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `consultas.leer` | Consultas y posiciones | No |
| `rendimiento_paginas.leer` | Por URL | No |
| `palabras_clave.investigar` | Volúmenes y relacionadas | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-01 · Estratega de Contenidos y SEO
- DW-11 · Rendimiento y Paid Media

## Skills que lo utilizan
[[SK-PLAN-EDITORIAL]], [[SK-INVESTIGACION-SEO]], SK-SEO-ONPAGE, SK-INFORME-RENDIMIENTO

## Seguridad
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-11-rendimiento-paid-media]]
- [[MCP-ADS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CMS]]
- [[MCP-NEWSLETTER]]
