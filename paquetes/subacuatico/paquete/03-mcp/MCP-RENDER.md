---
id: MCP-RENDER
tipo: mcp
nombre: Render y montaje
version: 1.0.0
estado: borrador
origen: "Desarrollar (sobre FFmpeg)"
agentes_autorizados: [DW-06, DW-07]
requiere_aprobacion: no
---

# MCP-RENDER · Render y montaje

## Propósito
Montaje, transcodificación, subtítulos y mezcla de audio.

## Origen e implementación
- **Origen**: Desarrollar (sobre FFmpeg)
- **Implementación sugerida**: Servicio de render con plantillas de montaje (EDL/JSON) y perfiles por plataforma.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `montaje.crear / renderizar` | Montaje desde lista de planos | No |
| `subtitulos.*` | Generar, sincronizar, incrustar | No |
| `audio.mezclar / normalizar` | Mezcla y sonoridad | No |
| `transcodificar` | Formatos por plataforma | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-06 · Productor de Vídeo y Animación
- DW-07 · Voz y Audio

## Skills que lo utilizan
[[SK-MONTAJE-VIDEO]], [[SK-SUBTITULADO]], [[SK-MUSICA-Y-SONIDO]]

## Seguridad
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-06-productor-video-animacion]]
- [[DW-07-voz-audio]]
- [[MCP-ADS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-NEWSLETTER]]
- [[MCP-VOZ]]
