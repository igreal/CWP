# KB-ORG-04 · MCP, tools y concesiones

Clases: **lectura** (sin efectos), **interna** (escribe en el grafo o en CWP), **externa** (efecto fuera: envío de email; siempre con aprobación humana).

## mcp-ic-web · puerto 8130

Webs públicas de competidores: cambios, precios y sitemaps

| Tool | Clase | Concedida a |
|---|---|---|
| `fuente_verificar` | lectura | DW-01, DW-10, DW-22 |
| `web_vigilar` | interna | DW-01 |
| `web_texto` | lectura | DW-01, DW-11, DW-23 |
| `sitemap_novedades` | interna | DW-01 |
| `web_barrido` | interna | DW-01 |

## mcp-ic-registros · puerto 8131

BORME, BOE y SEC EDGAR

| Tool | Clase | Concedida a |
|---|---|---|
| `borme_buscar` | lectura | DW-02 |
| `boe_buscar` | lectura | DW-02 |
| `edgar_buscar` | lectura | DW-02 |
| `registros_barrido` | interna | DW-02 |

## mcp-ic-publico · puerto 8132

PLACSP, TED y BDNS

| Tool | Clase | Concedida a |
|---|---|---|
| `placsp_buscar` | lectura | DW-03 |
| `ted_buscar` | lectura | DW-03 |
| `bdns_buscar` | lectura | DW-03 |
| `publico_barrido` | interna | DW-03 |

## mcp-ic-innovacion · puerto 8133

Patentes EPO, OpenAlex y GitHub

| Tool | Clase | Concedida a |
|---|---|---|
| `patentes_buscar` | lectura | DW-04 |
| `publicaciones_buscar` | lectura | DW-04 |
| `releases_github` | lectura | DW-04 |
| `innovacion_barrido` | interna | DW-04 |

## mcp-ic-talento · puerto 8134

Ofertas de empleo en ATS públicos

| Tool | Clase | Concedida a |
|---|---|---|
| `ofertas_ats` | lectura | DW-05 |
| `talento_resumen` | lectura | DW-05 |
| `talento_barrido` | interna | DW-05 |

## mcp-ic-voz · puerto 8135

Reseñas App Store y Google

| Tool | Clase | Concedida a |
|---|---|---|
| `resenas_app` | lectura | DW-06 |
| `resenas_google` | lectura | DW-06 |
| `voz_barrido` | interna | DW-06 |

## mcp-ic-medios · puerto 8136

Noticias GDELT y RSS

| Tool | Clase | Concedida a |
|---|---|---|
| `noticias_buscar` | lectura | DW-07 |
| `rss_leer` | lectura | DW-07 |
| `medios_barrido` | interna | DW-07 |

## mcp-ic-mercado · puerto 8137

Anuncios Meta, ranking Tranco y cuota de voz SEO

| Tool | Clase | Concedida a |
|---|---|---|
| `anuncios_activos` | lectura | DW-08 |
| `ranking_web` | lectura | DW-08 |
| `cuota_voz_seo` | lectura | DW-08 |
| `mercado_barrido` | interna | DW-08 |

## mcp-ic-grafo · puerto 8138

Grafo temporal del mercado, ACH, predicciones y wargames

| Tool | Clase | Concedida a |
|---|---|---|
| `vigilancia_obtener` | lectura | DW-00, DW-10, DW-19, DW-22 |
| `entidad_buscar` | lectura | DW-01, DW-02, DW-03, DW-07, DW-09 |
| `entidad_alta` | interna | DW-02, DW-09 |
| `relacion_alta` | interna | DW-09 |
| `entidad_ficha` | lectura | DW-09, DW-11, DW-12, DW-13, DW-15, DW-16, DW-17, DW-19, DW-20, DW-21, DW-23 |
| `evento_registrar` | interna | DW-04, DW-07, DW-08 |
| `eventos_consultar` | lectura | DW-00, DW-01, DW-02, DW-03, DW-04, DW-05, DW-06, DW-07, DW-08, DW-09, DW-10, DW-11, DW-12, DW-13, DW-14, DW-15, DW-16, DW-17, DW-18, DW-19, DW-20, DW-21, DW-23 |
| `eventos_marcar_revisados` | interna | DW-11 |
| `resumen_periodo` | lectura | DW-00, DW-10, DW-11, DW-18 |
| `hipotesis_registrar` | interna | DW-12 |
| `hipotesis_listar` | lectura | DW-11, DW-12, DW-13, DW-16, DW-18 |
| `prediccion_registrar` | interna | DW-12, DW-14, DW-17 |
| `predicciones_listar` | lectura | DW-11, DW-14, DW-18, DW-23 |
| `prediccion_resolver` | interna | DW-14 |
| `track_record` | lectura | DW-00, DW-14, DW-18 |
| `perfil_obtener` | lectura | DW-11, DW-12, DW-13, DW-16, DW-17, DW-20 |
| `perfil_guardar` | interna | DW-16 |
| `wargame_registrar` | interna | DW-17 |

## mcp-ic-difusion · puerto 8139

Boletines por email a listas de distribución

| Tool | Clase | Concedida a |
|---|---|---|
| `listas_obtener` | lectura | DW-00, DW-18, DW-19 |
| `boletin_preparar` | interna | DW-18, DW-19 |
| `boletin_verificar` | interna | DW-18, DW-19, DW-23 |
| `boletin_obtener` | lectura | DW-13, DW-18, DW-19, DW-21, DW-22, DW-23 |
| `boletin_enviar_prueba` | externa | DW-18, DW-19 |
| `boletin_enviar` | externa | DW-18, DW-19 |
| `suscripcion_baja` | interna | DW-21 |
| `boletines_listar` | lectura | DW-00, DW-18, DW-21 |

## mcp-ic-crm · puerto 8140

Ganadas/perdidas frente a competidores (HubSpot, lectura)

| Tool | Clase | Concedida a |
|---|---|---|
| `crm_posicion` | lectura | DW-15 |
| `crm_barrido` | interna | DW-15 |

## MCP de CWP reutilizados

| Servidor | Tool | Clase | Concedida a |
|---|---|---|---|
| mcp-gmail | `gmail_buscar` | lectura | DW-07, DW-21 |
| mcp-gmail | `gmail_leer` | lectura | DW-07, DW-21 |
| mcp-docs | `docs_crear` | interna | DW-20 |
| mcp-docs | `docs_actualizar` | interna | DW-20 |
| mcp-sheets | `sheets_consultar` | lectura | DW-20 |
| mcp-sheets | `sheets_escribir` | interna | DW-20 |

`gmail_enviar` no se concede a nadie: el único canal de salida es `mcp-ic-difusion:boletin_enviar`, con aprobación.

## Notas relacionadas
- [[KB-ORG-01-organigrama]]
- [[KB-ORG-05-canales]]
- [[KB-FUE-01-catalogo-fuentes]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
