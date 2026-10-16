---
id: MCP-CWP-CORE
tipo: mcp
nombre: Núcleo Kiril
version: 1.0.0
estado: borrador
origen: "Propio de Kiril"
agentes_autorizados: [DW-00, DW-01, DW-02, DW-03, DW-04, DW-05, DW-06, DW-07, DW-08, DW-09, DW-10, DW-11, DW-12, DW-13, DW-14, DW-15, DW-16, DW-17]
requiere_aprobacion: no
---

# MCP-CWP-CORE · Núcleo Kiril

## Propósito
Piezas, proyectos, clientes, entidades (puntos, especies, centros), tareas, bus de eventos, verificaciones, QA, cumplimiento, aprobaciones humanas y agenda de GPU.

## Origen e implementación
- **Origen**: Propio de Kiril
- **Implementación sugerida**: Servidor MCP nativo sobre PostgreSQL.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `piezas.* / tareas.*` | Ciclo de vida de piezas y tareas | No |
| `clientes.* / entidades.*` | Clientes y entidades de la ontología | No |
| `eventos.publicar / suscribir` | Bus de eventos | No |
| `verificaciones.* / qa.* / cumplimiento.*` | Registros de DW-04, DW-16, DW-09 (incluye veto) | No |
| `aprobaciones.solicitar / leer` | Bandeja humana; emite token de un solo uso ligado al hash de la pieza | No |
| `gpu.solicitar_franja / agenda` | Reservas de cómputo | No |
| `kb.proponer_cambio` | Propuestas a la base de conocimiento | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-00 · Coordinador de Producción
- DW-01 · Estratega de Contenidos y SEO
- DW-02 · Investigador Documentalista
- DW-03 · Redactor Editorial
- DW-04 · Verificador Científico y de Seguridad
- DW-05 · Director de Arte Sintético
- DW-06 · Productor de Vídeo y Animación
- DW-07 · Voz y Audio
- DW-08 · Localización
- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-11 · Rendimiento y Paid Media
- DW-12 · Directorio de Centros
- DW-13 · Ejecutivo de Cuentas
- DW-14 · Comercial y Partnerships
- DW-15 · Gestor de Activos
- DW-16 · Control de Calidad Visual
- DW-17 · Administración y Facturación

## Skills que lo utilizan
SK-PRIORIZAR-PLANIFICAR, SK-RESUMIR-PROYECTO, SK-BRIEFING, SK-EVALUAR-TRANSPARENCIA-IA, SK-RETIRADA-CONTENIDO, SK-CAMPANA-PAGO, SK-ONBOARDING-CLIENTE

## Seguridad
- Auditoría de todas las llamadas.
- Una pieza con veto activo no puede recibir aprobación.
- Toda llamada se registra en la auditoría de Kiril con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.
