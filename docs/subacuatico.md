# Subacuático en CWP 3.2 · conectores y despliegue

Paquete de organización: `paquetes/subacuatico-afiliados` (empresa híbrida para el medio de buceo Subacuático, monetizado con afiliación). Este documento cubre la parte técnica: conectores MCP nuevos, datos, credenciales y pruebas.

## Conectores

| Servicio | Puerto | Fichero | API |
|---|---|---|---|
| `mcp-wordpress` | 8120 | `servers/wordpress_server.py` | REST de WordPress (contraseña de aplicación) + plugin Redirection |
| `mcp-youtube` | 8121 | `servers/youtube_server.py` | YouTube Data v3 + YouTube Analytics v2 (perfil OAuth «medios») |
| `mcp-meta` | 8122 | `servers/meta_server.py` | Instagram con inicio de sesión de Instagram (graph.instagram.com) |
| `mcp-tiktok` | 8123 | `servers/tiktok_server.py` | Content Posting API (publicación directa) |
| `mcp-analitica` | 8124 | `servers/analitica_server.py` | GA4 Data API + Search Console (perfil «medios») |
| `mcp-afiliados` | 8125 | `servers/afiliados_server.py` | SQLite + `programas.yaml` |
| `mcp-media` | 8126 | `servers/media_server.py` (`Dockerfile.media` con ffmpeg) | Gemini (imagen, Veo, voz) + Pexels + Pillow/ffmpeg |
| `mcp-investigacion` | 8127 | `servers/investigacion_server.py` | RSS, Reddit, autocompletado de Google, Brave Search, WoRMS, GBIF, Wikipedia |

Reutiliza `mcp-sheets` (BacklogSubacuatico, alias `backlog`), `mcp-gmail` y `mcp-docs`.

Comunes (`mcp-servers/shared/`): `subacuatico.py` (carpeta de pieza, metadatos, divulgación, trabajos en segundo plano, colas de publicación), `wp_client.py`, `gemini.py`, `montaje.py`. `google_client.py` admite perfiles de token (`GOOGLE_PERFIL=medios` → `token-medios.json`).

## Datos (`datos/subacuatico`, no se versiona)

`piezas/<SUB-AAAA-nnnn>/` · `afiliados/{programas.yaml,afiliados.db,informes/}` · `credenciales/{instagram,tiktok}.json` · `marca/` · `musica/` · `trabajos/` · `colas/`.

## Variables (`.env.mac`)

```
SUBACUATICO_MODO_PUBLICACION=privado
WP_URL=https://www.subacuatico.com
WP_USER=
WP_APP_PASSWORD=
GA4_PROPERTY_ID=
GSC_SITE=sc-domain:subacuatico.com
YOUTUBE_CHANNEL_ID=UCMvt8GlFzRbJQyoauaKDzCQ
TIKTOK_CLIENT_KEY=
TIKTOK_CLIENT_SECRET=
TIKTOK_REDIRECT_URI=https://www.subacuatico.com/tiktok-callback
PEXELS_API_KEY=
BRAVE_API_KEY=
GEMINI_MODELO_IMAGEN=gemini-nano-banana-2.1
GEMINI_MODELO_VIDEO=veo-3.1-generate-preview
GEMINI_MODELO_VOZ=gemini-3.8-flash-tts
```

## Comandos

```bash
./cwp-mac.sh google-autorizar           # Sheets/Gmail/Docs/Drive (cuenta de Subacuático)
./cwp-mac.sh subacuatico-preparar       # BacklogSubacuatico + carpetas + programas.yaml (--demo)
./cwp-mac.sh google-autorizar-medios    # YouTube, YouTube Analytics, GA4, Search Console
./cwp-mac.sh instagram-autorizar <TOKEN>
./cwp-mac.sh tiktok-autorizar
./cwp-mac.sh subacuatico-estado
```

## Diseño de seguridad

1. **Modo de publicación** (variable de entorno, no lo puede cambiar un agente): en `privado` nada se hace público.
2. **Divulgación obligatoria** comprobada por los conectores (YouTube, Instagram, TikTok) según `metadatos.json` de la pieza (`afiliacion`, `patrocinio`, `ia`).
3. **Concesión tool a tool**: solo DW-06 publica; `gmail_enviar` no se concede; no hay tools de borrado.
4. **Aprobación humana** de cada publicación (HUM-04) y de cada compromiso de marca (HUM-05; canal `compromisos-marca` con aprobación).
5. **Trabajos largos** (montaje, Veo, subidas) en segundo plano: ninguna llamada MCP supera ~100 s.

## Cargador: canales del bus

`org_package_loader` carga ahora los **canales de mensajería** de la tabla «Canales» de `KB-ORG-05` (slug, suscriptores DW-xx → slugs de agente, aprobación). La sustitución de la organización borra los canales anteriores (los mensajes se conservan).

## Pruebas

```bash
cd mcp-servers && python -m pytest tests/test_subacuatico.py -q      # 29 tests (incluye montaje real con ffmpeg si está)
cd backend && python -m pytest tests/test_org_package_subacuatico.py -q
```

## Procesos en vivo (Consola › Procesos › «En vivo»)

Cada paso de los SOP declara sus **skills** (columna `Skill` de la tabla de pasos) y el mapa
muestra, por paso: agente, skills (marca *no concedida* si el agente no la tiene), herramientas,
y su estado de ejecución — **bloqueado › en ejecución › pendiente › hecho** — con contadores de
tareas ejecutadas / en ejecución / pendientes / bloqueadas y la lista de bloqueos.

Fuentes del estado (`GET /org/processes/{id}/live?dias=7`):

- **Seguimiento** (frontmatter `seguimiento` del [[SOP-01]]): lee `BacklogSubacuatico` con
  `mcp-sheets · sheets_consultar` (caché 60 s; «Actualizar» fuerza lectura). Cada fila se coloca
  en un paso por `Estado` → pasos candidatos, desempatando con `Responsable actual` (DW-xx/HUM-xx).
  `Devuelto` = retrabajo (bloqueo); sin cambios > `bloqueo_horas` (48 h) = bloqueada.
- **Actividad CWP** (ventana de 7 días): ciclos, aprobaciones pendientes, mensajes del bus
  retenidos/pendientes, avisos, consultas, errores de programadas y expedientes. Las referencias
  `SUB-AAAA-NNNN` en títulos/resúmenes vinculan el trabajo con la pieza.
- Los pasos humanos (HUM-xx) muestran las esperas de los agentes que supervisan.

Sin `seguimiento`, las piezas se deducen solo de las referencias en la actividad.
El refresco es automático cada 15 s (pausable). La URL `?vista=vivo` abre directamente el modo.

## Notas relacionadas
- [[plan-2bajocero]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
