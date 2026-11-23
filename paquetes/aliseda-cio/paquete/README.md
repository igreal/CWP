---
id: ORG-ALISEDA-CIO
tipo: paquete-organizacion
nombre: Aliseda — Oficina del CIO (dirección IT corporativa)
plataforma_destino: CWP
version: 1.0.0
fecha: 2026-11-23
estado: listo para importación
idioma: es-ES
---

# Aliseda · Oficina del CIO — Paquete de organización para CWP

Oficina digital del CIO de Aliseda. Ámbito: **solo dirección IT corporativa** — reuniones de seguimiento, control presupuestario y control de sistemas. Sistemas de referencia: **Jira** (proyectos e incidencias), **Infor ION** (sin API: se lee vía Sheets/Excel exportado) y **Azure** (costes, alertas, disponibilidad).

Un único humano, **HUM-01 (el CIO)**, decide y firma todo; los **5 Digital Workers** preparan: el parte diario, la preparación y actas de reuniones con compromisos, el estado de proyectos desde Jira, el control presupuestario (gasto vs presupuesto, Azure, licencias, ION) y la supervisión de sistemas. Todo en **N1 (HITL)**: solo borradores, nada se envía ni se publica.

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama, rol humano, gobierno y guardarraíles, orquestación, arquitectura | Unidades, puestos, políticas |
| `01-agentes/` | 5 Digital Workers (DW-00 … DW-04) | Agentes |
| `02-skills/` | 7 skills `SK-*` | Skills publicadas |
| `03-mcp/` | 7 conectores `MCP-*` con sus tools y clasificación de gobierno | Conectores MCP (Jira activo; Azure pendiente) |
| `04-conocimiento/` | Plan estratégico, presupuesto, contratos, políticas de seguridad, seguridad/ética, KPIs | Base de conocimiento |
| `05-procedimientos/` | 3 SOP de la oficina | Procesos con carriles y pasos |
| `06-plantillas/` | Plantillas de documento | Conocimiento |
| `07-implantacion/` | Puesta en marcha y activación de triggers | Conocimiento |

## Convenciones

- IDs estables: `DW-nn` agentes, `HUM-nn` roles humanos, `SK-*` skills, `MCP-*` conectores, `KB-*` conocimiento, `SOP-nn` procedimientos.
- Todos los agentes operan en **N1 (HITL)**: ninguna salida sale de CWP sin validación de HUM-01. `gmail_enviar`, `jira_crear_issue`, `jira_comentar` y `jira_transicionar` no se conceden a ningún agente.
- Infor ION no tiene API: su ejecución se lee de la exportación que la oficina deposita en el cuaderno de control (Sheets) o en Excel.
- El conocimiento funcional (plan estratégico, presupuesto, contratos, políticas) arranca como **placeholder pendiente de destilar** de los documentos del CIO.

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/aliseda-cio/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
