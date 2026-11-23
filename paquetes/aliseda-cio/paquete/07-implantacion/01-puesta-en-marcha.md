---
id: IMPLANTACION-01
tipo: conocimiento-global
nombre: Puesta en marcha de la oficina del CIO
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Puesta en marcha

## Orden sugerido

1. **Semana 0**: crear la empresa «aliseda-cio» en Plataforma (o la que se elija — `apply` sustituye la organización entera del destino), cargar el paquete y asignar la persona real a HUM-01 (config.yaml → humanos, o Organización → Organigrama).
2. **Conectores**: credenciales `JIRA_*` para activar MCP-JIRA (descomentar su endpoint en config.yaml y recargar); Google OAuth (`google-autorizar`) para Sheets/Docs/Gmail; M365 con los buzones y sitios autorizados.
3. **Cuaderno de control**: crear el Google Sheets con las pestañas `Presupuesto`, `Ejecucion_ION`, `Costes_Azure`, `Licencias`, `Proyectos`, `Compromisos`, `Reuniones`, `Incidentes`, `Alertas_Azure`, `Disponibilidad` y dar acceso a la cuenta de servicio.
4. **Datos**: poblar `Proyectos` (claves Jira), `Presupuesto` (capítulos/partidas), `Licencias` y la primera exportación de ION en `Ejecucion_ION`; rellenar sistemas críticos y SLAs de KB-ORG-06.
5. **Conocimiento**: destilar plan estratégico, presupuesto, contratos y políticas en los KB-* (arrancan como placeholder).
6. **Sombra**: agentes en N1 durante 1-2 semanas revisando cada borrador; ajustar umbrales y JQL a la realidad.
7. **Operativo**: activar triggers (ver [[IMPLANTACION-02]]) cuando la tasa de aceptación de borradores lo justifique.
8. **MCP-AZURE**: cuando exista el servicio, activar su endpoint; hasta entonces, mantener `Costes_Azure`/`Alertas_Azure` por exportación.

## Lo que nunca se automatiza

- Todo envío, convocatoria o distribución de documentos.
- Escritura en Jira (crear, comentar, transicionar).
- Decisiones sobre presupuesto, compromisos y prioridades.
- Actuación sobre sistemas o incidentes.

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[IMPLANTACION-02]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
