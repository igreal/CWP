---
id: KB-AFILIACION
tipo: conocimiento-global
nombre: Programas de afiliación y funcionamiento de los enlaces
version: 2.0.0
estado: vigente
responsable: HUM-05
ambito: DW-01, DW-02, DW-03, DW-05, DW-06, DW-07, DW-08, DW-09
---

# Programas de afiliación

La fuente de verdad es `datos/subacuatico/afiliados/programas.yaml` (MCP-AFILIADOS `af_programas`). Este documento explica el porqué y las reglas; los ids, el estado activo y las condiciones exactas están allí. Comisiones y cookies son orientativas (`⚠ verificar` en el panel de cada red).

## Programas de referencia

| Id | Programa | Tipo | Para qué piezas | Comisión / cookie (orientativo) | Reglas clave |
|---|---|---|---|---|---|
| `amazon_es` | Amazon Afiliados España | Equipo | Iniciación y accesorios (máscaras, aletas, linternas, bolsas estancas, cámaras de acción, antivaho, ordenadores de gama de entrada) | 1-10 % según categoría; 24 h | Frase obligatoria de Amazon; sin precios copiados; sin `/ir/`; tracking ID por canal |
| `awin_tradeinn` | Tradeinn · Scubastore (⚠ verificar red) | Equipo | Catálogo especializado completo: reguladores, jackets, trajes, ordenadores, equipo técnico y de foto | ≈ 3-6 % / ≈ 30 días | Ficha exacta del producto; subid por `clickref` |
| `awin_decathlon` | Decathlon (⚠ verificar red) | Equipo | Snorkel, iniciación, gama económica (Subea) | ⚠ | — |
| `booking` | Booking.com | Viaje | Alojamiento en guías de destino (cerca del centro o puerto) | % de la comisión de Booking | `label` = subid |
| `getyourguide` | GetYourGuide | Viaje | Bautizos, snorkel, excursiones de buceo | ≈ 8 % / ≈ 31 días | `cmp` = subid |
| `civitatis` | Civitatis | Viaje | Actividades en español (España y LATAM) | ≈ 8 % | `cmp` = subid |
| `liveaboard` | LiveAboard.com | Viaje | Cruceros de buceo por destino y ruta | ⚠ (ticket alto) | Enlazar a la búsqueda del destino; sin precios fijos |
| `seguro_buceo` | Seguro de viaje y buceo (a elegir) | Viaje | Toda guía de destino y crucero | ⚠ | Sin consejo de coberturas concretas |

Un programa **inactivo** no genera enlaces: DW-08 avisa a HUM-05 cuando una pieza lo necesita (canal `alertas-afiliacion` o `notificar_usuario`).

## Seguimiento: subid por pieza y canal

`af_generar_enlace(programa, pieza, canal, url)` genera el enlace con el identificador **`<pieza>-<canal>`** (`sub-2026-0007-web`, `-yt`, `-ys`, `-ig`, `-tt`, `-nl`). Cada red lo devuelve en sus informes (Awin `clickref`, Booking `label`, GetYourGuide/Civitatis `cmp`; Amazon por tracking ID distinto por canal). Así cada comisión se atribuye a una pieza y un canal (`af_importar_ingresos`, `af_informe`).

## Enlaces cortos `/ir/`

Para todos los programas salvo Amazon, el texto enlaza a `https://www.subacuatico.com/ir/<slug>` (redirección 307 del plugin Redirection, creada con `wp_crear_redireccion`). Ventajas: enlaces limpios en YouTube y en la bio, cambio de destino sin tocar la pieza si el producto se agota, y clics medibles en GA4. Los enlaces llevan siempre `rel="sponsored noopener"`.

## Dónde va cada enlace

| Canal | Ubicación | Divulgación |
|---|---|---|
| Blog | Tabla comparativa, ficha de cada producto (botón) y cierre; máximo 1 enlace por producto y sección | Aviso arriba, antes del primer enlace (+ frase de Amazon) |
| YouTube | Descripción: primeras 2-3 líneas con los 1-3 enlaces principales; resto en bloque «Equipo mencionado» | Primeras líneas de la descripción + rótulo en el vídeo al mencionar productos |
| Shorts / TikTok / Reels | No hay enlaces clicables: «enlace en la bio / descripción del canal» → página de enlaces del blog (`/enlaces`) | En el texto de la publicación |
| Instagram | Enlace en la bio a `/enlaces` (página del blog con las piezas recientes) | Primera línea del pie de foto |

## Ingresos

HUM-05 descarga cada mes (día 3) los informes CSV de cada red a `afiliados/informes/` con el nombre `<programa>-<AAAA-MM>.csv`. DW-08 los importa (`af_importar_ingresos`) y DW-07 incorpora la comisión por pieza a la pestaña Métricas y al informe mensual.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/conocimiento/08-afiliacion-programas|08-afiliacion-programas]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-07-responsable-analitica|DW-07-responsable-analitica]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/09-afiliacion-playbook|09-afiliacion-playbook]]
