---
id: SK-RESUMIR-PROYECTO
tipo: skill
nombre: Resumir proyecto o cliente
categoria: Operaciones
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-00, DW-13]
mcp_requeridos: [MCP-CWP-CORE]
mcp_opcionales: [MCP-ODOO]
---

# SK-RESUMIR-PROYECTO · Resumir proyecto o cliente

## Descripción
Genera un resumen operativo de un proyecto o cliente: estado de piezas, bloqueos, aprobaciones pendientes, próximas entregas y conversaciones recientes.

## Cuándo usarla
Cuando un agente autorizado (DW-00, DW-13) necesite: genera un resumen operativo de un proyecto o cliente: estado de piezas, bloqueos, aprobaciones pendientes, próximas entregas y conversaciones recientes.

## Entradas
- proyecto_id o cliente_id
- Enfoque

## Procedimiento
1. Listar piezas por estado.
2. Destacar bloqueos, vetos y fechas en riesgo.
3. Resumir últimas interacciones.
4. Proponer siguientes pasos.

## Salidas
- Resumen ≤ 15 líneas con IDs

## Validaciones y guardarraíles
- Solo datos del proyecto/cliente indicado.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CWP-CORE`

## MCP opcionales (si el agente los tiene)
- `MCP-ODOO`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.
