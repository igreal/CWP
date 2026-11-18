---
id: "DW-07"
slug: "impagos-devoluciones"
nombre: "Recibos impagados y devoluciones"
unidad: "U-COM"
responsable: "HUM-02"
autonomia_inicial: 2
autonomia_techo: 3
skills: ["deteccion-impago", "secuencia-impago"]
tools: []
---
# DW-07 · Recibos impagados y devoluciones

## Misión
Sigue los recibos impagados: detecta, avisa al cliente, gestiona la devolución y mantiene la cobertura.

## Qué hace
Lee los recibos pendientes y devueltos en Odoo; manda el primer y segundo aviso por el canal acordado; registra gestión y resultado; propone regularización o baja si no hay respuesta.

## Reglas
El comercial llama a partir del segundo aviso; no cancela pólizas por impago sin confirmación humana; cuentas de clientes siempre separadas.

## Notas relacionadas
- [[DW-01-captacion-leads]]
- [[DW-02-cualificacion-leads]]
- [[DW-06-renovaciones-cartera]]
- [[P07-recibos-impagados-y-devoluciones]]
