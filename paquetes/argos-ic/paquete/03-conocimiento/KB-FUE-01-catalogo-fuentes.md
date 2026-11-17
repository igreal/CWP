---
id: KB-FUE-01
nombre: Catálogo de fuentes
area: inteligencia/
---

# Catálogo de fuentes

| Capa | Fuente | Acceso | Clave / coste | MCP |
|---|---|---|---|---|
| Web | Webs públicas de competidores (páginas, tarifas, sitemaps) | HTTP con robots.txt | — | mcp-ic-web |
| Corporativo | BORME sección A (BOE datos abiertos) | API pública | — | mcp-ic-registros |
| Regulación | BOE sumario diario | API pública | — | mcp-ic-registros |
| Corporativo | SEC EDGAR (texto completo) | API pública | User-Agent con contacto | mcp-ic-registros |
| Público | PLACSP (sindicación ATOM) | Feed público | — | mcp-ic-publico |
| Público | TED (API v3 de búsqueda) | API pública | — | mcp-ic-publico |
| Público | BDNS (Sistema Nacional de Publicidad de Subvenciones) | API pública | — | mcp-ic-publico |
| Innovación | EPO Open Patent Services | API | `IC_EPO_KEY/SECRET` (gratuita con cupo) | mcp-ic-innovacion |
| Innovación | OpenAlex | API pública | `IC_CONTACT_EMAIL` recomendado | mcp-ic-innovacion |
| Innovación | GitHub releases | API pública | `IC_GITHUB_TOKEN` opcional | mcp-ic-innovacion |
| Talento | Greenhouse, Lever, Workable, SmartRecruiters (APIs públicas de ofertas) | API pública | — | mcp-ic-talento |
| Voz | App Store (RSS de reseñas) | Feed público | — | mcp-ic-voz |
| Voz | Google Places API (New) | API | `IC_GOOGLE_PLACES_KEY` (pago por uso) | mcp-ic-voz |
| Medios | GDELT DOC 2.0 | API pública | — | mcp-ic-medios |
| Medios | RSS/Atom de salas de prensa y medios | Feed público | — | mcp-ic-medios |
| Medios | Newsletters de la competencia (buzón de vigilancia) | Gmail de la empresa | Google conectado | mcp-gmail |
| Publicidad | Biblioteca de Anuncios de Meta (cobertura completa en la UE) | API | `IC_META_ADS_TOKEN` (identidad verificada) | mcp-ic-mercado |
| Mercado | Tranco (ranking de dominios) | API pública | — | mcp-ic-mercado |
| Mercado | DataForSEO SERP | API | `IC_DATAFORSEO_*` (pago, opcional) | mcp-ic-mercado |
| Interno | HubSpot (oportunidades, solo lectura) | API | `IC_HUBSPOT_TOKEN` | mcp-ic-crm |

## Excluidas

LinkedIn, Facebook, Instagram, X, Glassdoor, Indeed, InfoJobs y Trustpilot (sus términos prohíben la extracción automatizada) y cualquier fuente que requiera iniciar sesión. Lista en `IC_DENY_HOSTS`.

## Pendientes (5.x)

Google Ads Transparency (sin API oficial), Teams/LinkedIn (sin vía lícita), bases de pago de tráfico (Similarweb) y de financiación (Crunchbase, PitchBook) con contrato.

## Notas relacionadas
- [[KB-ORG-04-mcp-tools]]
- [[lectura-newsletters-competencia]]
- [[KB-LEG-01-marco-legal]]
- [[KB-MET-02-senales-y-relevancia]]
