---
id: ORG-2BAJOCERO-MEDIO
tipo: paquete-organizacion
nombre: Medio de contenidos 2bajocero — kit base de un vertical (empresa híbrida)
plataforma_destino: CWP
version: 3.0.0
fecha: 2026-11-08
estado: listo para importación
idioma: es-ES
---

# Medio de [[contenidos]] 2bajocero — kit base de un vertical

Kit común que instala cada departamento-vertical de 2bajocero: un medio digital en español que publica en web, YouTube, Instagram, TikTok, Facebook y Telegram y vive de productos propios, B2B, afiliación y compromisos con marcas. Una **empresa híbrida**: puestos humanos que deciden, aprueban y responden, y trece **Digital Workers (DW)** que ejecutan el proceso de publicación de punta a punta y se coordinan por el bus de mensajería de CWP. La marca, el público, las fuentes, los pilares y las skills de ideación de cada vertical están en el conocimiento propio de su departamento (KB-MARCA, KB-ORG-01 y sus skills): este kit no nombra ningún vertical.

El proceso que se automatiza: **Vigía de tendencias y Director Creativo → Planificación → Redacción y Vídeo → Calidad → Publicación → Analítica → Director Creativo**, con el backlog del departamento (KB-BACKLOG) y el MCP de contenidos como columna vertebral (estados Borrador → Pendiente → Planificado → Pendiente de Revisión → Revisado → Publicado).

Sistemas conectados por MCP: contenidos (piezas, cuentas y publicaciones por departamento), Gmail (marcas), Google Docs, WordPress, YouTube, Instagram, TikTok, Google Analytics 4 + Search Console, afiliados (catálogo, enlaces e ingresos), estudio de medios e investigación (RSS por departamento, Reddit, autocompletado, web).

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama y RACI, roles humanos, gobierno y guardarraíles, orquestación (eventos y canales del bus), arquitectura | Unidades, puestos, políticas, canales de mensajería |
| `01-agentes/` | 13 Digital Workers (DW-00 … DW-12) | Agentes |
| `02-skills/` | Skills `SK-*` | Skills publicadas |
| `03-mcp/` | 12 conectores `MCP-*` con sus tools y su clasificación de gobierno | Conectores MCP activos |
| `04-conocimiento/` | Backlog, tipos de pieza, afiliación (programas y playbook), canales, SEO, guía de estilo y visual, normativa de publicidad e IA, seguridad y ética del vertical, temporadas, KPIs, referentes (los propios del vertical los sustituye su departamento) | Base de conocimiento |
| `05-procedimientos/` | 11 SOP | Procesos con carriles y pasos |
| `06-plantillas/` | Plantillas de artículo, descripciones, pies de foto, divulgaciones y correos a marcas | Conocimiento |
| `07-implantacion/` | Puesta en marcha, credenciales y hoja de ruta de autonomía | Conocimiento |

## Convenciones

- IDs: `DW-nn` agentes, `HUM-nn` puestos humanos, `SK-*` skills, `MCP-*` conectores, `KB-*` conocimiento, `SOP-nn` procedimientos, `TPL-*` plantillas. Las piezas llevan el prefijo de su vertical (`<PRE>-AAAA-nnnn`, definido en la skill SK-MANTENER-BACKLOG del departamento).
- Autonomía `N0`–`N3` (`KB-ORG-04`). Los agentes trabajan solos hasta «Revisado»; **publicar, contraer compromisos con marcas y responder en público requiere aprobación humana** (HITL), y el MCP de contenidos bloquea la publicación sin QA, etiqueta de IA y aprobación.
- Skills propias del departamento: `conocimiento_departamentos/<vertical>/skills/SK-*.md` sustituyen a la skill del kit con el mismo id.
- Lo marcado `⚠ verificar` (comisiones, cookies, umbrales legales) se confirma antes de usarlo.

## Notas relacionadas
- [[plan-2bajocero]]
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/2bajocero/kit-base/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[03-checklist-importacion]]
