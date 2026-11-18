---
id: SK-ILUSTRACION-CIENTIFICA-TECNICA
tipo: skill
nombre: Ilustración científica y técnica
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-05, DW-06]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM, MCP-RAG]
mcp_opcionales: []
---

# SK-ILUSTRACION-CIENTIFICA-TECNICA · Ilustración científica y técnica

## Descripción
Produce ilustraciones de especies con rasgos diagnósticos y de equipo, señales y procedimientos de buceo.

## Cuándo usarla
Cuando un agente autorizado (DW-05, DW-06) necesite: produce ilustraciones de especies con rasgos diagnósticos y de equipo, señales y procedimientos de buceo.

## Entradas
- Dossier de especie o procedimiento
- Estilo de ilustración

## Procedimiento
1. Listar rasgos obligatorios (diagnósticos o técnicos).
2. Generar con referencias anatómicas/técnicas permitidas.
3. Añadir rotulación si procede.
4. Enviar a validación experta.

## Salidas
- Ilustración + lista de rasgos comprobados

## Validaciones y guardarraíles
- Validación de HUM-06 obligatoria antes de aprobación.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`
- `MCP-RAG`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[DW-06-productor-video-animacion]]
- [[SK-AVATAR-CONSISTENTE]]
- [[SK-PRODUCTO-EN-ESCENA]]
- [[SK-VERIFICAR-ESPECIES]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
