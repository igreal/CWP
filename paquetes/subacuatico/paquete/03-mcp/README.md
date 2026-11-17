---
id: KB-CATALOGO-MCP
tipo: catalogo
nombre: Catálogo de MCP y matriz de acceso
version: 1.0.0
estado: borrador
---

# Catálogo de servidores MCP

20 servidores MCP. Principio rector: **el modelo razona, las herramientas actúan y calculan**. Publicar, retirar, programar envíos masivos, activar campañas o cambiar presupuestos exige un *token* de aprobación de un solo uso emitido por CWP y ligado al hash de la pieza aprobada.

| ID | Nombre | Origen | Acciones con token |
|---|---|---|---|
| [MCP-CWP-CORE](MCP-CWP-CORE.md) | Núcleo CWP | Propio de CWP | 0 |
| [MCP-COMFYUI](MCP-COMFYUI.md) | ComfyUI | Adaptar (API de ComfyUI; existen servidores MCP comunitarios) | 0 |
| [MCP-VOZ](MCP-VOZ.md) | Voz (TTS) | Adaptar (motor TTS local con modelos de licencia comercial) | 0 |
| [MCP-RENDER](MCP-RENDER.md) | Render y montaje | Desarrollar (sobre FFmpeg) | 0 |
| [MCP-PROCEDENCIA](MCP-PROCEDENCIA.md) | Procedencia y marca de agua | Adaptar (herramientas abiertas C2PA + librería de marca de agua) | 0 |
| [MCP-DAM](MCP-DAM.md) | Gestor de activos digitales | Adaptar (DAM autoalojado con API REST) | 0 |
| [MCP-CMS](MCP-CMS.md) | CMS [[subacuatico]].com | Adaptar (API REST del CMS) | 2 |
| [MCP-REDES](MCP-REDES.md) | Redes sociales | Adaptar (planificador autoalojado + APIs oficiales) | 2 |
| [MCP-ADS](MCP-ADS.md) | Publicidad | Adaptar (APIs oficiales) | 2 |
| [MCP-NEWSLETTER](MCP-NEWSLETTER.md) | Newsletter | Adaptar (gestor autoalojado con API) | 1 |
| [MCP-ANALITICA](MCP-ANALITICA.md) | Analítica | Adaptar (analítica web autoalojada + YouTube Analytics) | 0 |
| [MCP-SEO](MCP-SEO.md) | SEO | Adaptar (Google Search Console API + proveedor de datos de palabras clave ⚠ decidir) | 0 |
| [MCP-ODOO](MCP-ODOO.md) | Odoo | Adaptar (JSON-RPC) | 0 |
| [MCP-EMAIL](MCP-EMAIL.md) | Email | Existente (IMAP/SMTP) | 0 |
| [MCP-FIRMA](MCP-FIRMA.md) | Firma electrónica | Adaptar (solución de firma autoalojada) | 0 |
| [MCP-RAG](MCP-RAG.md) | Base de conocimiento | Propio | 0 |
| [MCP-BIODIVERSIDAD](MCP-BIODIVERSIDAD.md) | Biodiversidad | Adaptar (APIs públicas de WoRMS, GBIF, OBIS, iNaturalist) | 0 |
| [MCP-OCEANO](MCP-OCEANO.md) | Datos oceanográficos | Adaptar (Copernicus Marine, Open-Meteo Marine, Puertos del Estado) | 0 |
| [MCP-GEO](MCP-GEO.md) | Geografía y batimetría | Adaptar (OpenStreetMap/Nominatim, EMODnet Bathymetry, capas oficiales de espacios protegidos) | 0 |
| [MCP-WEB](MCP-WEB.md) | Investigación web | Existente (búsqueda + lector) | 0 |

## Matriz agente × MCP

| MCP | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CWP-CORE | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| COMFYUI | ● |  |  |  |  | ● | ● |  |  |  |  |  |  |  |  |  | ● |  |
| VOZ |  |  |  |  |  |  |  | ● |  |  |  |  |  |  |  |  |  |  |
| RENDER |  |  |  |  |  |  | ● | ● |  |  |  |  |  |  |  |  |  |  |
| PROCEDENCIA |  |  |  |  |  |  |  |  |  | ● |  |  |  |  |  | ● |  |  |
| DAM |  |  | ● | ● | ● | ● | ● | ● |  | ● | ● |  |  | ● |  | ● | ● |  |
| CMS |  | ● |  | ● |  |  |  |  | ● | ● | ● |  | ● |  |  |  |  |  |
| REDES |  |  |  |  |  |  |  |  |  | ● | ● | ● |  |  |  |  |  |  |
| ADS |  |  |  |  |  |  |  |  |  |  |  | ● |  |  |  |  |  |  |
| NEWSLETTER |  |  |  |  |  |  |  |  |  |  | ● | ● |  |  |  |  |  |  |
| ANALITICA |  | ● |  |  |  |  |  |  |  |  |  | ● |  |  | ● |  |  |  |
| SEO |  | ● |  |  |  |  |  |  |  |  |  | ● |  |  |  |  |  |  |
| ODOO | ● |  |  |  |  |  |  |  |  |  |  | ● | ● | ● | ● | ● |  | ● |
| EMAIL |  |  |  |  |  |  |  |  |  | ● | ● |  | ● | ● | ● |  |  | ● |
| FIRMA |  |  |  |  |  |  |  |  |  | ● |  |  |  | ● | ● |  |  |  |
| RAG | ● | ● | ● | ● | ● | ● | ● |  | ● | ● | ● |  | ● | ● | ● |  | ● | ● |
| BIODIVERSIDAD |  |  | ● |  | ● |  |  |  | ● |  |  |  |  |  |  | ● |  |  |
| OCEANO |  |  | ● |  | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |
| GEO |  |  | ● |  | ● | ● |  |  |  |  |  |  | ● |  |  |  |  |  |
| WEB |  | ● | ● |  | ● |  |  |  |  | ● |  |  | ● |  | ● |  |  |  |

Columnas: número de DW (00 = DW-00 … 16 = DW-16).

## Prioridad de desarrollo

1. **Fase 1 (producción interna)**: CWP-CORE, RAG, COMFYUI, DAM, PROCEDENCIA, BIODIVERSIDAD, WEB, GEO, OCEANO.
2. **Fase 2 (medio propio)**: CMS, REDES, NEWSLETTER, ANALITICA, SEO, VOZ, RENDER, EMAIL.
3. **Fase 3 (negocio)**: ODOO, FIRMA, ADS.

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[MCP-GEO]]
- [[MCP-OCEANO]]
- [[paquetes/subacuatico/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
