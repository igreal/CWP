---
id: SK-ASIENTOS-CONTAPLUS
tipo: skill
nombre: Preparar asientos para ContaPlus
categoria: Contabilidad
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTAPLUS]
mcp_opcionales: []
---

# SK-ASIENTOS-CONTAPLUS · Preparar asientos para ContaPlus

## Descripción
Construye, valida y entrega asientos (cuotas, derramas, fondo de reserva, regularizaciones) en un lote de enlace.

## Cuándo usarla
Cualquier asiento que no sea una factura: emisión de cuotas, derramas aprobadas, traspasos.

## Entradas
- Acuerdo o instrucción de HUM-03
- Plan contable

## Procedimiento
1. Construir los apuntes con subcuentas de 8 dígitos.
2. Comprobar el cuadre y conceptos ≤ 25 caracteres.
3. `contaplus_validar_asientos` y corregir.
4. `contaplus_preparar_enlace` con nombre de lote descriptivo.
5. Informar a HUM-03 con carpeta, rango de asientos y total.

## Salidas
- Lote pendiente con LEEME.txt

## Validaciones y guardarraíles
- Nunca decir que está contabilizado hasta que HUM-03 confirme la importación.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[SK-CONCILIACION-BANCARIA]]
- [[SK-CONTABILIZAR-FACTURA]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[MCP-CONTAPLUS]]
- [[04-plan-contable-comunidades]]
