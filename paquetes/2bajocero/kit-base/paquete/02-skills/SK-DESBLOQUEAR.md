---
id: SK-DESBLOQUEAR
tipo: skill
nombre: Desbloquear o escalar una pieza atascada
categoria: Coordinación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: [MCP-MEDIA]
---

# SK-DESBLOQUEAR · Desbloquear o escalar una pieza atascada

## Descripción
Reclama al responsable de una pieza parada y escala si no avanza.

## Cuándo usarla
En el barrido de las 17:00 o al recibir una incidencia.

## Entradas
- Pieza atascada
- Historial de reclamaciones

## Procedimiento
1. Comprobar en la carpeta (pieza_listar) qué falta.
2. Reclamar al agente responsable por mensaje directo (tipo pregunta).
3. Si ya se reclamó en las últimas 24 h, notificar_usuario(problema) al supervisor humano del agente.
4. Anotar en Notas «[Coordinación] reclamado/escalado <fecha>».

## Salidas
- Reclamación o escalado registrado

## Validaciones y guardarraíles
- Una reclamación por pieza y agente cada 24 h como máximo.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-MEDIA`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PARTE-PRODUCCION|SK-PARTE-PRODUCCION]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-TRASPASO-BUS|SK-TRASPASO-BUS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[SK-PRIORIZAR-TRABAJO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-DESBLOQUEAR|SK-DESBLOQUEAR]]
