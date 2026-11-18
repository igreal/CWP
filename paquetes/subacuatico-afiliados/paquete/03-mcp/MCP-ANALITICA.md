---
id: MCP-ANALITICA
tipo: mcp
nombre: Analítica web (GA4 y Search Console)
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-analitica:8124/sse
requiere_aprobacion: no
---

# MCP-ANALITICA · Analítica web (GA4 y Search Console)

## Propósito
Métricas de www.[[subacuatico]].com: páginas, fuentes de tráfico, clics en enlaces de afiliado, búsquedas de Google y oportunidades SEO.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/analitica_server.py` (Google Analytics Data API v1beta y Search Console API) con el perfil OAuth «medios». Variables `GA4_PROPERTY_ID` y `GSC_SITE`.
- **Endpoint en CWP**: `http://mcp-analitica:8124/sse` (servicio `mcp-analitica` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `ga4_informe` | Informe libre de GA4 | No | read |
| `ga4_paginas` | Páginas más vistas con usuarios, tiempo de interacción medio y tasa de interacción | No | read |
| `ga4_fuentes` | Sesiones por canal de captación (Organic Search, Organic Social, Direct, Referral, Email…) | No | read |
| `ga4_clics_afiliados` | Clics salientes a enlaces de afiliado por página y enlace (evento GA4_EVENTO_AFILIADO, por defecto «click» de medición mejorada filtrado por /ir/ y dominios de afiliación) | No | read |
| `ga4_tiempo_real` | Usuarios activos en los últimos 30 minutos por página | No | read |
| `gsc_consultas` | Search Console: búsquedas de Google con clics, impresiones, CTR y posición media | No | read |
| `gsc_oportunidades` | Búsquedas y páginas con potencial (posición 5-20 o CTR bajo): ideas para el backlog y actualizaciones | No | read |
| `metricas_pieza` | Resumen de una pieza del blog: GA4 (vistas, usuarios, interacción, clics de afiliado) y Search Console (clics, impresiones, posición) para su URL | No | read |

`read` = lectura · `write` = produce ficheros o registros internos de Subacuático · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Solo lectura.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
