---
id: SK-REDACTAR-COMUNICACION
tipo: skill
nombre: Redactar comunicación
categoria: Operaciones
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-12, DW-13, DW-14, DW-17]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: []
---

# SK-REDACTAR-COMUNICACION · Redactar comunicación

## Descripción
Redacta mensajes a clientes, centros, colaboradores o proveedores con el tono de la casa y plantillas cuando existan.

## Cuándo usarla
Cuando un agente autorizado (DW-12, DW-13, DW-14, DW-17) necesite: redacta mensajes a clientes, centros, colaboradores o proveedores con el tono de la casa y plantillas cuando existan.

## Entradas
- Propósito
- Destinatario
- Datos verificados
- Plantilla TPL-xx opcional

## Procedimiento
1. Elegir plantilla.
2. Rellenar solo con datos verificados.
3. Adaptar al canal.
4. Incluir siguiente paso y plazo.
5. Identificarse como asistente digital en primer contacto.

## Salidas
- Mensaje listo para envío

## Validaciones y guardarraíles
- Sin promesas no autorizadas (fechas, precios, resultados).
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-12-directorio-centros]]
- [[DW-13-ejecutivo-cuentas]]
- [[DW-14-comercial-partnerships]]
- [[DW-17-administracion-facturacion]]
- [[SK-BRIEFING]]
- [[SK-COPY-REDES]]
- [[SK-NEWSLETTER]]
- [[paquetes/subacuatico/paquete/02-skills/SK-PROPUESTA-COMERCIAL|SK-PROPUESTA-COMERCIAL]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
