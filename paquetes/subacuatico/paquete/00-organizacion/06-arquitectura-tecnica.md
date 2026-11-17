---
id: KB-ORG-06
tipo: documentacion-plataforma
nombre: Arquitectura técnica de referencia
version: 1.0.0
estado: borrador
ambito: HUM-05, DW-00
---

# Arquitectura técnica de referencia

Sobre la infraestructura propia (nodo ZGX + NAS Synology), con servicios autoalojados siempre que sea viable.

```mermaid
flowchart LR
  subgraph ZGX["Nodo ZGX"]
    CWP[CWP<br/>agentes, piezas, aprobaciones, auditoría]
    OLL[Ollama<br/>modelo de lenguaje]
    CUI[ComfyUI<br/>imagen · vídeo · upscaling]
    TTS[Servicio de voz<br/>TTS local]
    FF[Render<br/>FFmpeg]
    C2[Servicio de procedencia<br/>C2PA + marca de agua]
    PG[(PostgreSQL + pgvector)]
    N8N[n8n]
    MCPS[Servidores MCP]
  end

  subgraph NAS["NAS Synology"]
    DAM[DAM<br/>activos y licencias]
    ODOO[Odoo<br/>CRM, proyectos, facturación]
    BAK[Copias]
  end

  subgraph WEB["Publicación"]
    CMS[subacuatico.com<br/>CMS]
    SOC[Planificador social<br/>autoalojado]
    NL[Newsletter<br/>autoalojada]
    ANA[Analítica web<br/>autoalojada]
  end

  subgraph EXT["Externos"]
    PLAT[Instagram · Facebook · YouTube · TikTok · LinkedIn]
    ADS[Meta Ads · Google Ads]
    BIO[WoRMS · GBIF · OBIS · iNaturalist]
    OCE[Copernicus Marine · Open-Meteo Marine · Puertos del Estado]
    GSC[Google Search Console]
  end

  CWP <--> OLL & PG & MCPS
  MCPS <--> CUI & TTS & FF & C2 & DAM & ODOO & CMS & SOC & NL & ANA & N8N
  SOC --> PLAT
  MCPS <--> ADS & BIO & OCE & GSC
  DAM & ODOO --> BAK
```

| Componente | Función | Notas |
|---|---|---|
| CWP | Registro de agentes, skills, MCP, piezas, bus de eventos, bandejas de aprobación, auditoría | PostgreSQL |
| Ollama | Modelo de lenguaje para todos los DW | Un único modelo residente |
| ComfyUI | Generación de imagen y vídeo con *workflows* versionados | Ya desplegado como stack independiente en el ZGX |
| Servicio de voz | TTS local con voces con licencia comercial o cedidas | Sin clonación sin consentimiento |
| Servicio de procedencia | Firma C2PA, marca de agua, verificación | Certificado de firma de la empresa en bóveda |
| DAM | Biblioteca de activos con metadatos, licencias, consentimientos y procedencia | Opción autoalojada (p. ej. ResourceSpace) ⚠ decidir |
| Odoo | CRM, proyectos de cliente, presupuestos, facturación | Instancia en NAS |
| CMS | [[subacuatico]].com | Acceso vía API REST |
| Planificador social | Programación multiplataforma | Opción autoalojada (p. ej. Postiz) ⚠ decidir |
| Newsletter | Envíos a suscriptores | Opción autoalojada (p. ej. Listmonk) |
| Analítica web | Métricas sin *cookies* de terceros | Opción autoalojada (p. ej. Matomo/Plausible) |

## Seguridad

- Acceso externo solo por Cloudflare Tunnel (webhooks, CMS) y Tailscale (equipo).
- Credenciales de redes, *ads* y firma C2PA en bóveda; los modelos nunca ven secretos.
- Presupuestos de *ads* con límites duros en la propia plataforma publicitaria además de la aprobación en CWP.
- Copias 3-2-1 del DAM (los activos son el patrimonio de la empresa).

## Notas relacionadas
- [[DW-00-coordinador-produccion]]
- [[MCP-DAM]]
- [[MCP-PROCEDENCIA]]
- [[MCP-VOZ]]
- [[02-configuracion-modelos-gpu]]
