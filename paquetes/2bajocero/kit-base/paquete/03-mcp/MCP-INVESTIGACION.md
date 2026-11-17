---
id: MCP-INVESTIGACION
tipo: mcp
nombre: Investigación y verificación
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-investigacion:8127/sse
requiere_aprobacion: no
---

# MCP-INVESTIGACION · Investigación y verificación

## Propósito
Radar de temas y verificación: novedades de la competencia (RSS), dudas reales (Reddit), búsquedas sugeridas por Google, lectura de webs, búsqueda web y verificación de especies (WoRMS, GBIF).

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/investigacion_server.py`. Fuentes RSS en `INV_FUENTES_RSS`; búsqueda web con `BRAVE_API_KEY` (opcional).
- **Endpoint en CWP**: `http://mcp-investigacion:8127/sse` (servicio `mcp-investigacion` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `inv_competencia_rss` | Últimos artículos de los feeds RSS/Atom indicados en `fuentes_rss` (los de tu departamento; si se omite, los de INV_FUENTES_RSS) | No | read |
| `inv_autocompletar` | Búsquedas que sugiere Google en español para una consulta del vertical | No | read |
| `inv_reddit` | Hilos más votados de Reddit en las comunidades indicadas por el departamento | No | read |
| `inv_leer_web` | Texto limpio de una página web para documentarse (fuentes oficiales, fichas técnicas de fabricantes, normativa, estudios) | No | read |
| `inv_buscar_web` | Búsqueda web (Brave Search API; requiere BRAVE_API_KEY) | No | read |
| `inv_especie` | Verifica una especie marina: nombre científico aceptado y clasificación (WoRMS) y número de registros de presencia en GBIF (total y, si se indica, en el país ISO-2: EG, ES, MV, ID, MX…) | No | read |
| `inv_wikipedia` | Resumen de Wikipedia (contexto general; contrastar con fuentes primarias antes de publicar) | No | read |
| `inv_fecha` | Fecha y hora actuales en Madrid (para planificar con fechas reales) | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Solo lectura de fuentes públicas.
- Lo leído sirve para documentarse: no se copia (`KB-NORMATIVA-PUBLICIDAD` §4).
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
