---
id: SOP-03
tipo: procedimiento
nombre: Revisión diaria de sistemas
version: 1.0.0
estado: vigente
propietario: DW-03
aprobador: HUM-01
---

# [[SOP-03]] · Revisión diaria de sistemas

| # | Paso | Quién | Salida | Plazo |
|---|---|---|---|---|
| 1 | Incidentes abiertos en Jira (JQL de incidentes, críticos, SLA vencido) | DW-03 | Lista de incidentes | 07:30 laborable |
| 2 | Alertas Azure activas y salud de recursos críticos (o pestañas si no hay conector) | DW-03 | Alertas | 07:35 |
| 3 | Disponibilidad del mes por sistema crítico vs SLA objetivo (KB-ORG-06) | DW-03 | Tabla disponibilidad | 07:40 |
| 4 | Actualizar pestañas Incidentes, Alertas_Azure, Disponibilidad | DW-03 | Cuaderno al día | 07:40 |
| 5 | Incidente crítico/fuera de SLA → aviso inmediato (incidente_critico) | DW-03 | Alerta a HUM-01 + DW-01 | Inmediato |
| 6 | Redactar revisión (SK-CONTROL-SISTEMAS) para el parte diario | DW-03 | Resumen a DW-00 | 07:45 |
| 7 | Tendencia de tickets semanal y focos recurrentes | DW-03 | Informe de tendencia | Semanal |

## Notas relacionadas
- [[SK-CONTROL-SISTEMAS]]
- [[DW-03-ops-control-sistemas]]
- [[MCP-JIRA]]
- [[MCP-AZURE]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
