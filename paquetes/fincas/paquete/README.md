---
id: ORG-FINCAS-PISUERGA
tipo: paquete-organizacion
nombre: Administración de Fincas Pisuerga — Despacho de administración de comunidades de propietarios
plataforma_destino: CWP
version: 1.0.0
fecha: 2026-09-28
estado: listo para importación
idioma: es-ES
---

# Administración de Fincas Pisuerga — Paquete de organización para CWP

Despacho profesional de **administración de fincas** que gestiona comunidades de propietarios en régimen de propiedad horizontal (Ley 49/1960, LPH) en Valladolid y Madrid. Un equipo humano colegiado y reducido decide, firma y responde; los **Digital Workers (DW)** hacen el trabajo repetitivo: bandeja de correo, incidencias, juntas y actas, contabilidad en ContaPlus, recibos y morosidad, presupuestos de proveedores, calendario de obligaciones e informes a presidentes.

Sistemas reales conectados por MCP: **Gmail** (buzón del despacho), **Google Sheets** (registro maestro), **Google Docs** (convocatorias, actas, certificados) y **ContaPlus** (una empresa por comunidad).

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama, roles humanos, gobierno y guardarraíles, orquestación, arquitectura | Unidades, puestos, políticas |
| `01-agentes/` | 10 Digital Workers (DW-00 … DW-09) | Agentes |
| `02-skills/` | 30 skills `SK-*` | Skills publicadas |
| `03-mcp/` | 4 conectores `MCP-*` con sus tools y su clasificación de gobierno | Conectores MCP activos |
| `04-conocimiento/` | Normativa (LPH, mayorías, morosidad, fiscalidad, mantenimiento), plan contable, registro maestro, estilo, servicios, KPIs, protección de datos | Base de conocimiento |
| `05-procedimientos/` | 10 SOP del despacho | Procesos con carriles y pasos |
| `06-plantillas/` | Plantillas de correo y textos tipo | Conocimiento |
| `07-implantacion/` | Puesta en marcha | Conocimiento (documentación) |

## Convenciones

- IDs estables: `DW-nn` agentes, `HUM-nn` roles humanos, `SK-*` skills, `MCP-*` conectores, `KB-*` conocimiento, `SOP-nn` procedimientos, `TPL-*` plantillas.
- Autonomía `N0`–`N3` (ver `KB-ORG-04`). Todos arrancan en **N1 (propone)**: nada sale del despacho sin revisión humana. Los agentes dejan borradores en Gmail, documentos en Docs y lotes de asientos para importar; las personas envían, firman e importan.
- Normativa revisada a 28/09/2026. Lo que depende de interpretación judicial o de normativa autonómica/municipal va marcado con `⚠ verificar`.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/fincas/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/fincas/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[paquetes/fincas/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
