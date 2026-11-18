---
id: IMPLANTACION-01
tipo: conocimiento-global
nombre: Puesta en marcha del departamento
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Puesta en marcha

## Orden sugerido

1. **Semana 0**: cargar el paquete en la empresa «aliseda», revisar la organización en la consola y asignar personas reales a los puestos HUM (config.yaml → humanos, o Organización → Organigrama).
2. **Datos**: depositar las listas de cribado (CSV/XLSX) en `datos/pbc/listas/` y crear el registro maestro en Sheets con las pestañas del área (Intervinientes, Expedientes, Alertas, Homologaciones, Consultas, Requerimientos, Controles, Formacion).
3. **Sombra**: agentes en N0/N1 durante 1-2 semanas; revisar dictámenes y descartes a diario.
4. **Operativo**: activar triggers (config.yaml → activar_triggers) cuando la tasa de aceptación de propuestas supere el ~85 %.
5. **Continuo**: los informes anuales (memoria, autoevaluación, formación) se preparan con los datos reales del registro.

## Lo que nunca se automatiza

- Comunicaciones por indicios y contestaciones a autoridades (firma el Representante).
- Decisiones de admisión, rechazo, abstención y cierre de alertas.
- Consulta a la BDTR (la ejecuta una persona, última fase, solo para diligencia debida).

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
