---
id: SK-ANALIZAR-PROPUESTA
tipo: skill
nombre: Analizar y dictaminar propuestas
categoria: Propuestas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-PBC]
mcp_opcionales: [MCP-UTILS, MCP-DOCS]
---

# SK-ANALIZAR-PROPUESTA · Analizar y dictaminar propuestas

## Descripción
Analiza una operación de las líneas de negocio y redacta el dictamen PBC (aceptada / pendiente_documentacion / rechazada) con su evidencia.

## Cuándo usarla
Toda propuesta u operación que llega al área, individual o en lote.

## Entradas
- Documento de propuesta o lote de operaciones
- Intervinientes, importe, medio de pago, línea de negocio

## Procedimiento
1. Identificar línea (reos|npl|alquileres|excent|incentivos) e intervinientes.
2. Perímetro: alquiler solo si renta anual ≥120.000 € o mensual ≥10.000 €.
3. `pbc_medio_pago` para el medio de cobro/pago; prohibido o rechazado → rechazo propuesto.
4. `pbc_tipologias` de la línea: marcar señales presentes.
5. `pbc_scoring_riesgo` y [[SK-CLASIFICAR-RIESGO]] → nivel.
6. Dictamen (plantilla «dictamen_propuesta»): datos, evidencias, riesgo, resultado propuesto.
7. `pbc_registro` accion=anadir con el resultado propuesto.
8. Señales de sospecha → derivar a DW-05 sin comunicarlo.

## Salidas
- Dictamen propuesto y operación registrada

## Validaciones y guardarraíles
- «Pendiente_documentacion» si falta cualquier pieza exigible.
- Riesgo alto/PRP → decisión de HUM-01 y/o HUM-02.
- Nunca se informa del resultado a negocio ni a clientes.

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[DW-04-analisis-propuestas]]
- [[SK-INCENTIVOS]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-PBC]]
- [[MCP-UTILS]]
- [[07-lineas-negocio]]
- [[SOP-02-admision-y-propuesta]]
