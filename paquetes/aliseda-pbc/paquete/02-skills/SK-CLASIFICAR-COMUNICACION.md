---
id: SK-CLASIFICAR-COMUNICACION
tipo: skill
nombre: Clasificar comunicaciones del área
categoria: BPO
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-01]
mcp_requeridos: [MCP-GMAIL]
mcp_opcionales: [MCP-M365, MCP-SHEETS, MCP-UTILS]
---

# SK-CLASIFICAR-COMUNICACION · Clasificar comunicaciones del área

## Descripción
Identifica remitente y naturaleza de cada comunicación del área y la deriva al agente correcto.

## Cuándo usarla
En las rondas diarias del buzón o al llegar una comunicación suelta.

## Entradas
- Correos de Gmail/M365 y adjuntos
- Registro maestro (remitentes conocidos)

## Procedimiento
1. Leer el mensaje y su hilo.
2. Identificar remitente en el registro.
3. Tipo principal: consulta-negocio · propuesta-operacion · documentacion-cliente · sospecha-interna · requerimiento-autoridad · homologacion · formacion · administrativo · spam.
4. Urgente si: requerimiento de autoridad, sospecha en operación en curso, positivo de screening.
5. Registrar en la pestaña, etiquetar CWP/…, depositar adjuntos y derivar según KB-ORG-05.

## Salidas
- Comunicación clasificada, registrada y derivada

## Validaciones y guardarraíles
- Sospecha y requerimiento solo a DW-05/HUM-04; nunca más copias.
- No abrir enlaces de desconocidos; adjuntos solo se depositan.

## MCP requeridos
- `MCP-GMAIL`

## Nivel de riesgo
Medio: una mala derivación retrasa un requerimiento o desvela una sospecha.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[DW-01-recepcion-clasificacion]]
- [[SK-RESPONDER-CONSULTA]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[MCP-M365]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[SOP-01-comunicaciones-entrantes]]
- [[SK-CLASIFICAR-CORREO]]
