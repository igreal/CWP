---
id: MCP-COMFYUI
tipo: mcp
nombre: ComfyUI
version: 1.0.0
estado: borrador
origen: "Adaptar (API de ComfyUI; existen servidores MCP comunitarios)"
agentes_autorizados: [DW-00, DW-05, DW-06, DW-16]
requiere_aprobacion: no
---

# MCP-COMFYUI · ComfyUI

## Propósito
Generación y edición de imagen y vídeo con *workflows* versionados.

## Origen e implementación
- **Origen**: Adaptar (API de ComfyUI; existen servidores MCP comunitarios)
- **Implementación sugerida**: ComfyUI ya desplegado en el ZGX; MCP propio que solo expone *workflows* del catálogo aprobado, con parámetros tipados.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `workflows.listar / ejecutar` | Ejecutar un *workflow* aprobado con parámetros | No |
| `cola.enviar / leer / priorizar` | Gestión de cola | No |
| `resultados.leer` | Recuperar salidas | No |
| `modelos.listar` | Modelos disponibles (solo lectura) | No |
| `gpu.estado` | Memoria y carga | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-00 · Coordinador de Producción
- DW-05 · Director de Arte Sintético
- DW-06 · Productor de Vídeo y Animación
- DW-16 · Control de Calidad Visual

## Skills que lo utilizan
[[SK-PRIORIZAR-PLANIFICAR]], [[SK-PROMPT-ESCENA-SUBACUATICA]], [[SK-GENERAR-IMAGEN]], [[SK-EDICION-IMAGEN]], [[SK-ILUSTRACION-CIENTIFICA-TECNICA]], [[SK-ESQUEMA-PUNTO-INMERSION]], [[SK-PRODUCTO-EN-ESCENA]], [[SK-AVATAR-CONSISTENTE]], [[SK-STORYBOARD]], [[SK-GENERAR-VIDEO]], [[SK-QA-VISUAL-IA]]

## Seguridad
- No permite cargar modelos ni nodos personalizados arbitrarios: el catálogo lo gestiona HUM-05.
- Toda salida va al DAM como candidata con ficha técnica.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-00-coordinador-produccion]]
- [[DW-05-director-arte-sintetico]]
- [[DW-06-productor-video-animacion]]
- [[DW-16-control-calidad-visual]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-RENDER]]
