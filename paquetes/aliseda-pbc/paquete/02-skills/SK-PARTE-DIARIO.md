---
id: SK-PARTE-DIARIO
tipo: skill
nombre: Parte diario de operaciones UPBC
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-PBC, MCP-SHEETS]
---

# SK-PARTE-DIARIO · Parte diario de operaciones UPBC

## Descripción
Resume la actividad del área del día anterior y lo pendiente con prioridad.

## Cuándo usarla
Cada mañana laborable (trigger) o a petición de HUM-02.

## Entradas
- Registro de operaciones (`pbc_registro`)
- Pestañas Expedientes, Alertas, Consultas, Requerimientos, Controles

## Procedimiento
1. `pbc_registro` accion=estadisticas y consultar del día: operaciones por línea, riesgo y resultado.
2. Cruzar con las pestañas: alertas abiertas, exámenes en curso (solo código), requerimientos con plazo, pendientes de documentación > 5 días.
3. Redactar: hecho ayer · pendiente por prioridad · bloqueos · propuesta de reasignación.

## Salidas
- Parte para HUM-02 (registro/borrador)

## Validaciones y guardarraíles
- Los exámenes se citan solo por código y fase; nada de fondo.
- Cifras solo del registro; si una fuente falla, se indica en el parte.

## MCP requeridos
- `MCP-PBC`, `MCP-SHEETS`

## Nivel de riesgo
Bajo: resumen interno sin efecto fuera.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/01-agentes/DW-00-coordinador-operaciones|DW-00-coordinador-operaciones]]
- [[SK-GESTION-ALERTAS]]
- [[SK-INFORMES-ANUALES]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SK-PARTE-OPERATIVO]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
