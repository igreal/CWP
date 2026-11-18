---
id: IMP-01
tipo: documentacion-proyecto
nombre: Puesta en marcha del departamento en CWP (Mac)
version: 2.0.0
estado: vigente
ambito: HUM-06
---

# Puesta en marcha

## 1. Arrancar y cargar la organización (una vez)

| Paso | Comando (Mac, carpeta CWP_3.2) | Resultado |
|---|---|---|
| Arrancar CWP y los conectores | `./cwp-mac.sh up` | Consola en http://127.0.0.1:5179 y conectores del departamento |
| Ver qué se carga | `./cwp-mac.sh cargar paquetes/2bajocero plan` | Resumen sin cambios |
| Ensayo completo | `./cwp-mac.sh cargar paquetes/2bajocero ensayo` | Carga y vuelve atrás |
| Cargar (sustituye la organización actual, con copia) | `./cwp-mac.sh cargar paquetes/2bajocero` → escribir `ORG-2BAJOCERO` | 7 puestos, 12 agentes, 37 skills, 11 MCP, 7 canales, 11 procesos |
| Estado de los conectores | `./cwp-mac.sh 2bajocero-estado` | Qué credenciales faltan |

## 2. Credenciales (en `.env.mac` y por comandos)

| Sistema | Qué hacer | Variable / comando |
|---|---|---|
| Google (Gmail, Docs, Drive) de la cuenta del departamento | `datos/google/credentials.json` (cliente OAuth «Aplicación de escritorio» con Gmail, Sheets, Docs y Drive API) | `./cwp-mac.sh google-autorizar` |
| Backlog | Nada que preparar: vive en la BD de [[MCP-CONTENIDOS]]. La primera vez, DW-01 fija el «Prefijo de piezas» de KB-MARCA con `contenidos_configurar` | Consola → chat de DW-01: «configura el prefijo» |
| YouTube, YouTube Analytics, GA4, Search Console | Habilitar las 4 APIs en el mismo proyecto de Google Cloud; autorizar con la cuenta del canal | `./cwp-mac.sh google-autorizar-medios` · `GA4_PROPERTY_ID`, `GSC_SITE`, `YOUTUBE_CHANNEL_ID` (opcional) |
| WordPress | Usuario con rol Editor, Perfil → Contraseñas de aplicación; plugin **Redirection** para `/ir/` | `WP_URL`, `WP_USER`, `WP_APP_PASSWORD` |
| Instagram | App de Meta con «API de Instagram con inicio de sesión de Instagram», cuenta profesional como tester, «Generate token» | `./cwp-mac.sh instagram-autorizar <TOKEN>` |
| TikTok | App con Login Kit + Content Posting API (Direct Post) y scopes `user.info.basic, video.publish, video.upload, video.list` | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REDIRECT_URI` · `./cwp-mac.sh tiktok-autorizar` |
| Gemini (imagen, Veo, voz) | La misma clave del LLM | `GEMINI_API_KEY` (ya está) · modelos `GEMINI_MODELO_*` |
| Pexels | Clave gratuita en pexels.com/api | `PEXELS_API_KEY` |
| Búsqueda web (opcional) | Brave Search API | `BRAVE_API_KEY` |
| Afiliación | HUM-05 rellena ids y `activo: true` | `datos/<departamento>/afiliados/programas.yaml` |
| Marca y música | `logo.png` (fondo transparente) y pistas con licencia | `datos/<departamento>/marca/`, `datos/<departamento>/musica/` |

Tras cambiar `.env.mac`: `./cwp-mac.sh up` (recrea los conectores con las variables nuevas).

## 3. Comprobaciones

1. Consola → Conectores MCP: los conectores del departamento en verde y con tools clasificadas (si alguno no respondía al cargar: «Descubrir tools»).
2. Supervisión → Mensajería → Canales: `revision`, `publicacion`, `publicado`, `aprendizajes`, `compromisos-marca` (con aprobación), `alertas-afiliacion`, `incidencias`.
3. Consultar a DW-00 «parte de producción» y a DW-01 «estado del backlog».
4. Pieza de prueba de punta a punta en **modo privado**: DW-01 → … → DW-06 (WordPress queda en borrador, YouTube privado, Instagram retenido, TikTok SELF_ONLY).

## 4. Tareas programadas

Se cargan **desactivadas**. Actívalas por fases (Organización → Agentes → Programadas, o `activar_triggers: true` y recargar) siguiendo `IMP-02`.

## 5. Paso a modo público

Solo cuando IMP-02 lo indique y con autorización de HUM-01: `MODO_PUBLICACION=publico` para el departamento en `.env.mac`, `./cwp-mac.sh up`, y pedir a DW-06 que reprograme lo retenido (`ig_reprogramar`, `tt_reprogramar`, `wp_programar`, `yt_actualizar_video`).

## Notas relacionadas
- [[plataforma-saas]]
- [[subacuatico]]
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
