---
id: SK-HOMOLOGACION-TERCEROS
tipo: skill
nombre: Homologación de APIs, GCIs, proveedores y empleados
categoria: BPO
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-06]
mcp_requeridos: [MCP-PBC, MCP-SHEETS]
mcp_opcionales: [MCP-UTILS]
---

# SK-HOMOLOGACION-TERCEROS · Homologación de terceros

## Descripción
Tramita la homologación PBC de APIs, GCIs, proveedores y empleados/agentes antes de su relación con Aliseda.

## Cuándo usarla
En cada alta o revisión periódica de terceros, y en análisis de nuevos productos/canales.

## Entradas
- Solicitud de homologación y documentación del tercero

## Procedimiento
1. Checklist documental (`pbc_checklist_documentacion`): identificación, titular real si PJ, actividad.
2. Cribado del tercero y de su titular real (deriva a DW-03).
3. `pbc_scoring_riesgo` con los factores del tercero.
4. Propuesta en «Homologaciones»: homologado / pendiente / desaconsejado + revisión periódica.
5. Nuevos productos/proyectos: informe PBC previo con medidas propuestas para el OCI (manual §7.4).

## Salidas
- Propuesta de homologación documentada

## Validaciones y guardarraíles
- Sin cribado favorable documentado no hay propuesta de homologado.
- Políticas de contratación: el criterio PBC se aplica igual a empleados y agentes.

## MCP requeridos
- `MCP-PBC`, `MCP-SHEETS`

## Nivel de riesgo
Medio.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[DW-06-homologacion-terceros]]
- [[SK-GESTION-ALERTAS]]
- [[SK-MDD-IDENTIFICACION]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[07-lineas-negocio]]
