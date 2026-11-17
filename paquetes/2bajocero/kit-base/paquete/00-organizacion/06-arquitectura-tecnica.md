---
id: KB-ORG-06
tipo: conocimiento-global
nombre: Arquitectura técnica y sistemas
version: 2.0.0
estado: vigente
ambito: todos los agentes; HUM-06
---

# Arquitectura técnica

```
Consola CWP ──▶ API CWP ──▶ LLM en la nube (Gemini / Qwen)
   Mi inbox            │  bus de mensajes (PostgreSQL + Redis Streams)
   Mensajería          │
                       ├─ MCP-CONTENIDOS  (mcp-contenidos:8128)   backlog, calendario, compromisos, métricas, conclusiones y radar (BD por empresa, aislada por departamento)
                       ├─ MCP-GMAIL        (mcp-gmail:8110)        correo de marcas y alianzas (solo borradores)
                       ├─ MCP-DOCS         (mcp-docs:8112)         propuestas y media kit
                       ├─ MCP-WORDPRESS    (mcp-wordpress:8120)    la web del departamento (KB-ORG-01 → Canales)
                       ├─ MCP-YOUTUBE      (mcp-youtube:8121)      canal, subidas, comentarios, YouTube Analytics
                       ├─ MCP-META         (mcp-meta:8122)         Instagram la cuenta de Instagram del departamento (cuenta_listar de MCP-CONTENIDOS)
                       ├─ MCP-TIKTOK       (mcp-tiktok:8123)       TikTok
                       ├─ MCP-ANALITICA    (mcp-analitica:8124)    GA4 + Search Console
                       ├─ MCP-AFILIADOS    (mcp-afiliados:8125)    programas, catálogo, enlaces, ingresos
                       ├─ MCP-MEDIA        (mcp-media:8126)        carpeta de la pieza, Gemini/Veo/voz, Pexels, ffmpeg
                       └─ MCP-INVESTIGACION(mcp-investigacion:8127) RSS, Reddit, autocompletado, web, WoRMS/GBIF
```

Todos los conectores del departamento comparten `datos/<departamento>` (en el contenedor `/data/<departamento>`):

| Carpeta | Contenido |
|---|---|
| `piezas/<PREFIJO>-AAAA-nnnn/` | Todo lo de una pieza (ver `KB-ORG-05` §2) |
| `afiliados/` | `programas.yaml` (HUM-05), `afiliados.db`, `informes/` (CSV de las redes) |
| `credenciales/` | Tokens de Instagram y TikTok (no se versionan) |
| `marca/` | `logo.png` y fuentes opcionales `fuente.ttf`, `fuente-negrita.ttf` |
| `musica/` | Pistas con licencia para vídeos (p. ej. de la Biblioteca de audio de YouTube) |
| `trabajos/`, `colas/` | Trabajos largos (montaje, Veo, subidas) y colas de Instagram/TikTok |

## Sistemas

| Sistema | Uso por los agentes | Límites |
|---|---|---|
| **Contenidos (BD de [[MCP-CONTENIDOS]])** | Backlog, calendario y registros: consultar por filtros, alta y cambios por código | Sin borrado; los estados no se saltan |
| **Gmail** | Leer correos de marcas y redes, etiquetar `CWP/…`, borradores de respuesta | Nunca enviar |
| **WordPress** | Borradores, medios, programación (`status=future`), redirecciones `/ir/` (plugin Redirection), comentarios | Publicar solo programando tras aprobación; modo privado = borrador |
| **YouTube** | Subida privada con `publishAt`, miniaturas, descripción, comentarios, Analytics | Cuota diaria de la API (subida ≈ 1.600 unidades) |
| **Instagram** | Cola local + publicación por la API (imagen, carrusel, reel, historia); estadísticas; comentarios | 100 publicaciones por API cada 24 h; medios por URL pública (se suben a WordPress) |
| **TikTok** | Cola local + publicación directa; estadísticas | Sin auditoría de la app solo se publica en privado (SELF_ONLY) |
| **GA4 / Search Console** | Páginas, fuentes, clics de afiliado, búsquedas y oportunidades | Search Console con 2-3 días de retraso |
| **Afiliados** | Programas activos, catálogo, enlaces con subid `<pieza>-<canal>`, verificación, ingresos | Programas inactivos no generan enlaces |
| **Estudio de medios** | Generar imágenes, clips y voz; banco Pexels; componer miniaturas; montar vídeo | Trabajos largos en segundo plano (`media_trabajo`) |
| **Investigación** | Competencia (RSS), Reddit, autocompletado de Google, leer webs, especies | Brave Search solo con clave |

## Modo de publicación

`MODO_PUBLICACION` del departamento en `.env.mac`: `privado` (por defecto) o `publico`. En privado: WordPress queda en borrador, YouTube privado sin fecha, Instagram retenido en la cola y TikTok SELF_ONLY. Lo cambia HUM-06 con autorización de HUM-01 (reinicio de los conectores). Las publicaciones retenidas no se liberan solas: DW-06 las reprograma tras el cambio.

## Modelos de IA por agente

Todos usan el modelo por defecto de CWP (Gemini Flash-Lite). Se recomienda `gemini:gemini-3.8-flash` para DW-03 (redacción larga) y DW-05 (revisión), en su ficha. Generación multimedia: `GEMINI_MODELO_IMAGEN`, `GEMINI_MODELO_VIDEO` (Veo) y `GEMINI_MODELO_VOZ`.

## Notas relacionadas
- [[subacuatico]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
