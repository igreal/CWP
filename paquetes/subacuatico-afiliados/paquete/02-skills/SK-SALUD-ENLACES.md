---
id: SK-SALUD-ENLACES
tipo: skill
nombre: Comprobar la salud de los enlaces
categoria: Afiliación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-08]
mcp_requeridos: [MCP-AFILIADOS]
mcp_opcionales: [MCP-WORDPRESS]
---

# SK-SALUD-ENLACES · Comprobar la salud de los enlaces

## Descripción
Detecta enlaces rotos o productos agotados y propone sustitutos.

## Cuándo usarla
Semanal (martes) y antes de campañas (Black Friday).

## Entradas
- Enlaces generados

## Procedimiento
1. af_verificar_enlaces.
2. Para cada problema: sustituto del catálogo y enlace nuevo.
3. Mensaje al canal alertas-afiliacion con pieza, enlace afectado y sustituto.

## Salidas
- Alertas con propuesta

## Validaciones y guardarraíles
- No tocar piezas publicadas directamente.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-AFILIADOS`

## MCP opcionales (si el agente los tiene)
- `MCP-WORDPRESS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.
