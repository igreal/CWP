---
id: SK-REQUERIMIENTO-SEPBLAC
tipo: skill
nombre: Contestación a requerimientos de autoridad
categoria: Control interno
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-PBC, MCP-DOCS]
mcp_opcionales: [MCP-SHEETS, MCP-UTILS]
---

# SK-REQUERIMIENTO-SEPBLAC · Contestación a requerimientos de autoridad

## Descripción
Prepara la respuesta a requerimientos de información del SEPBLAC u otras autoridades (salvo judiciales) con los datos del registro y del expediente.

## Cuándo usarla
Al recibir un requerimiento (DW-01 lo deriva) o por encargo de HUM-04.

## Entradas
- Requerimiento recibido y su plazo
- Registro, expedientes y documentación del área

## Procedimiento
1. Registrar el requerimiento (fecha, autoridad, plazo) en «Requerimientos».
2. Reunir exactamente lo pedido del registro (`pbc_registro`) y de los expedientes; nada de más.
3. Redactar la contestación con plantilla «contestacion_requerimiento»: datos solicitados, soporte documental, referencias.
4. Borrador para el Representante; registrar la respuesta cuando se remita.

## Salidas
- Contestación completa en borrador con soporte

## Validaciones y guardarraíles
- Solo se responde lo requerido y con soporte documental.
- Requerimientos judiciales → escalado directo a HUM-02.
- El envío lo realiza una persona; nunca el agente.

## MCP requeridos
- `MCP-PBC`, `MCP-DOCS`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[DW-05-examenes-especiales]]
- [[SK-EXAMEN-ESPECIAL]]
- [[SK-INFORMES-ANUALES]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[SOP-05-requerimientos-e-informes]]
- [[paquetes/aliseda-pbc/paquete/06-plantillas/plantillas|plantillas]]
