---
id: ORG-ALISEDA-PBC
tipo: paquete-organizacion
nombre: Aliseda — Departamento PBC (gestión subcontratada de PBC/FT)
plataforma_destino: CWP
version: 1.0.0
fecha: 2026-10-23
estado: listo para importación
idioma: es-ES
---

# Aliseda · Departamento PBC — Paquete de organización para CWP

Departamento que presta la **gestión subcontratada de prevención de blanqueo de capitales y financiación del terrorismo** (PBC/FT) para Aliseda y sus filiales, conforme a la Ley 10/2010 y el RD 304/2014, la práctica del SEPBLAC y la operativa real del área (manual PBC/FT V15, autoevaluación BCFT 2025, memoria 2025 y organigrama UPBC).

Un equipo humano decide, firma y responde ante el OCI, el Consejo y el SEPBLAC; los **Digital Workers** hacen el trabajo de análisis y documentación: admisión y diligencia debida, screening contra listas, análisis de propuestas (REOs, NPL, alquileres, Excent, incentivos), exámenes especiales, homologación de terceros, informes anuales y consultas de negocio.

Conector de dominio propio **[[MCP-PBC]]** (scoring EBR, cribado de listas, registro de operaciones, checklists de diligencia debida, tipologías, medios de pago) junto a Excel/ficheros, Google Sheets/Docs, Gmail y Microsoft 365.

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama, roles humanos, gobierno y guardarraíles, orquestación, arquitectura | Unidades, puestos, políticas |
| `01-agentes/` | 9 Digital Workers (DW-00 … DW-08) | Agentes |
| `02-skills/` | 15 skills `SK-*` | Skills publicadas |
| `03-mcp/` | 6 conectores `MCP-*` con sus tools y clasificación de gobierno | Conectores MCP activos |
| `04-conocimiento/` | Normativa, manual PBC, modelo de riesgo, tipologías, documentación, listas, líneas de negocio, memoria 2025, seguridad, KPIs | Base de conocimiento |
| `05-procedimientos/` | 5 SOP del área | Procesos con carriles y pasos |
| `06-plantillas/` | Plantillas de documento | Conocimiento |
| `07-implantacion/` | Puesta en marcha | Conocimiento |

## Convenciones

- IDs estables: `DW-nn` agentes, `HUM-nn` roles humanos, `SK-*` skills, `MCP-*` conectores, `KB-*` conocimiento, `SOP-nn` procedimientos.
- Todos los agentes arrancan en **N1 (propone)**: ninguna decisión sustantiva de PBC/FT se ejecuta sin validación humana. Las comunicaciones al SEPBLAC las firma el Representante.
- Contenido normativo basado en el manual V15 y los informes del área; verificar vigencia normativa antes de uso productivo.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[01-normativa]]
- [[paquetes/aliseda-pbc/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
