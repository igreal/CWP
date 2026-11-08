---
id: SK-METRICAS-DIARIAS
tipo: skill
nombre: Métricas diarias e histórico
categoria: Analítica
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-ANALITICA, MCP-CONTENIDOS]
mcp_opcionales: [MCP-YOUTUBE, MCP-META, MCP-TIKTOK, MCP-AFILIADOS]
---

# SK-METRICAS-DIARIAS · Métricas diarias e histórico

## Descripción
Recoge las métricas de todas las plataformas y las guarda por pieza y canal.

## Cuándo usarla
Cada día (07:00).

## Entradas
- Piezas publicadas

## Procedimiento
1. GA4 y Search Console del blog.
2. YouTube Analytics.
3. Instagram y TikTok.
4. Clics e ingresos de afiliación.
5. Una métrica por pieza y canal (registro_guardar(tipo="metrica", clave="<día>|<código>|<canal>")).

## Salidas
- Histórico diario

## Validaciones y guardarraíles
- Indicar el retraso de Search Console.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ANALITICA`
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`
- `MCP-META`
- `MCP-TIKTOK`
- `MCP-AFILIADOS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.
