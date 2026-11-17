---
id: MCP-VOZ
tipo: mcp
nombre: Voz (TTS)
version: 1.0.0
estado: borrador
origen: "Adaptar (motor TTS local con modelos de licencia comercial)"
agentes_autorizados: [DW-07]
requiere_aprobacion: no
---

# MCP-VOZ · Voz (TTS)

## Propósito
Síntesis de voz y diccionario de pronunciación.

## Origen e implementación
- **Origen**: Adaptar (motor TTS local con modelos de licencia comercial)
- **Implementación sugerida**: Servicio TTS en el ZGX con catálogo de voces aprobado.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `tts.sintetizar` | Locución con voz del catálogo | No |
| `voces.listar` | Catálogo y ámbitos de uso | No |
| `pronunciacion.*` | Diccionario de pronunciación | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-07 · Voz y Audio

## Skills que lo utilizan
[[SK-LOCUCION-SINTETICA]], [[SK-MUSICA-Y-SONIDO]]

## Seguridad
- Sin función de clonación expuesta; alta de voces nuevas solo por HUM-05 con consentimiento/licencia registrados.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-07-voz-audio]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[MCP-NEWSLETTER]]
- [[MCP-RENDER]]
