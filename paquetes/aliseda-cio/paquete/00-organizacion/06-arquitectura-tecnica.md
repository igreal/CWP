---
id: KB-ORG-06
tipo: conocimiento-global
nombre: Arquitectura técnica y fuentes de datos
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Arquitectura técnica

## Conectores MCP de la oficina

| MCP | Uso en la oficina |
|---|---|
| **[[MCP-JIRA]]** | Fuente de verdad de proyectos e incidencias: `jira_buscar` (JQL), `jira_incidencia` (detalle). Solo lectura — `jira_crear_issue`, `jira_comentar`, `jira_transicionar` no se conceden |
| **[[MCP-AZURE]]** | Propuesto, pendiente de construir: `azure_costes`, `azure_presupuestos`, `azure_recursos`, `azure_alertas`, `azure_salud_recursos`, `azure_metricas`. Hasta entonces, los datos Azure entran por exportación al cuaderno |
| **[[MCP-SHEETS]]** | **Cuaderno de control** de la oficina (registro maestro, ver abajo) |
| **[[MCP-DOCS]]** | Dosieres, actas, informes de comité y memoria TI desde las plantillas |
| **[[MCP-GMAIL]]** | Buzón de la oficina: convocatorias, adjuntos, borradores |
| **[[MCP-M365]]** | Correo y SharePoint corporativos de Aliseda (buzones y sitios autorizados) |
| **[[MCP-UTILS]]** | Excels exportados (Infor ION, costes, inventarios) y ficheros del área |

## Fuentes de verdad

- **Proyectos e incidencias**: Jira (`jira_buscar` con las JQL de referencia de [[MCP-JIRA]]).
- **Ejecución Infor ION**: **sin API** — la oficina deposita la exportación en la pestaña `Ejecucion_ION` del cuaderno o en Excel; siempre se cita la fecha de exportación.
- **Cuaderno de control (Google Sheets)**: registro maestro con pestañas `Presupuesto`, `Ejecucion_ION`, `Costes_Azure`, `Licencias`, `Proyectos`, `Compromisos`, `Reuniones`, `Incidentes`, `Alertas_Azure`, `Disponibilidad`.
- **Compromisos**: solo los del acta validada o la pestaña `Compromisos`; nada más cuenta como acuerdo.
- **Documentación**: borradores en Docs; lo aprobado lo firma y distribuye HUM-01.

## Sistemas críticos (placeholder — rellenar con el inventario real)

| Sistema | Criticidad | SLA objetivo | Fuente de estado |
|---|---|---|---|
| Infor ION (ERP) | Crítico | _por definir_ | Exportación + alertas |
| Jira Cloud | Alto | _por definir_ | Atlassian status |
| Microsoft 365 | Alto | _por definir_ | M365 service health |
| Microsoft Azure (infra) | Alto | _por definir_ | Azure Monitor |
| _…_ | _…_ | _…_ | _…_ |

## Trazabilidad y conservación

- Todo informe referencia su fuente (JQL, pestaña, fecha de exportación ION, alerta Azure).
- Compromisos y actas se conservan en `Reuniones`/`Compromisos` del cuaderno; la memoria TI recopila el año.
- La oficina opera solo con datos de su empresa: sin acceso a otras empresas ni registros.

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-AZURE|MCP-AZURE]]
- [[paquetes/aliseda-cio/paquete/04-conocimiento/02-presupuesto|02-presupuesto]]
