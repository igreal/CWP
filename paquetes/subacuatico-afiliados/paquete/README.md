---
id: ORG-SUBACUATICO
tipo: paquete-organizacion
nombre: Subacuático — Medio digital de buceo monetizado con afiliación (empresa híbrida)
plataforma_destino: CWP
version: 2.0.0
fecha: 2026-10-13
estado: listo para importación
idioma: es-ES
---

# Subacuático — Paquete de organización para CWP

Medio digital de buceo en español (www.[[subacuatico]].com, YouTube, Instagram @subacuatico_web y TikTok) que vive de la **afiliación** a tiendas de equipo de buceo y a plataformas de viajes y cruceros de buceo, y de los compromisos con marcas. Una **empresa híbrida**: siete puestos humanos que deciden, aprueban y responden, y doce **Digital Workers (DW)** que ejecutan el proceso de publicación de punta a punta y se coordinan por el bus de mensajería de CWP.

El proceso que se automatiza es el de `01 Proceso de Publicación de Subacuatico`: **Director Creativo → Planificación → Redacción y Vídeo → Calidad → Publicación → Analítica → Director Creativo**, con la hoja **BacklogSubacuatico** como columna vertebral (estados Borrador → Pendiente → Planificado → Pendiente de Revisión → Revisado → Publicado).

Sistemas conectados por MCP: Google Sheets (backlog), Gmail (marcas), Google Docs, WordPress, YouTube, Instagram, TikTok, Google Analytics 4 + Search Console, afiliados (catálogo, enlaces e ingresos), estudio de medios (Gemini imagen/Veo/voz, Pexels, ffmpeg) e investigación (RSS, Reddit, autocompletado, WoRMS/GBIF).

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama y RACI, roles humanos, gobierno y guardarraíles, orquestación (eventos y canales del bus), arquitectura | Unidades, puestos, políticas, canales de mensajería |
| `01-agentes/` | 12 Digital Workers (DW-00 … DW-11) | Agentes |
| `02-skills/` | Skills `SK-*` | Skills publicadas |
| `03-mcp/` | 11 conectores `MCP-*` con sus tools y su clasificación de gobierno | Conectores MCP activos |
| `04-conocimiento/` | Backlog, tipos de pieza, afiliación (programas y playbook), canales, SEO, guía de estilo y visual, normativa de publicidad e IA, seguridad del buceo, temporadas, KPIs | Base de conocimiento |
| `05-procedimientos/` | 11 SOP | Procesos con carriles y pasos |
| `06-plantillas/` | Plantillas de artículo, descripciones, pies de foto, divulgaciones y correos a marcas | Conocimiento |
| `07-implantacion/` | Puesta en marcha, credenciales y hoja de ruta de autonomía | Conocimiento |

## Convenciones

- IDs: `DW-nn` agentes, `HUM-nn` puestos humanos, `SK-*` skills, `MCP-*` conectores, `KB-*` conocimiento, `SOP-nn` procedimientos, `TPL-*` plantillas, `SUB-AAAA-nnnn` piezas (ID del backlog).
- Autonomía `N0`–`N3` (`KB-ORG-04`). Los agentes trabajan solos hasta «Revisado»; **publicar, contraer compromisos con marcas y responder en público requiere aprobación humana** (HITL). Además, los conectores arrancan en **modo de publicación privado** (`SUBACUATICO_MODO_PUBLICACION=privado`): aunque un agente lo intente, nada se hace público hasta que una persona cambia el modo.
- Lo marcado `⚠ verificar` (comisiones, cookies, umbrales legales) se confirma antes de usarlo.

## Notas relacionadas
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[03-checklist-importacion]]
