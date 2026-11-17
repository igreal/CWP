---
id: SOP-05
tipo: procedimiento
nombre: Cierre contable mensual de cada comunidad
version: 1.0.0
estado: vigente
propietario: DW-05
aprobador: HUM-03
---

# [[SOP-05]] · Cierre contable mensual de cada comunidad

Facturas del mes, conciliación bancaria, cuotas y lotes de ContaPlus revisados e importados antes del día 10.

| # | Paso | Quién | Salida | Plazo |
|---|---|---|---|---|
| 1 | Contabilizar facturas pendientes del mes | DW-05 | Lote de facturas | Días 1-5 |
| 2 | Conciliar banco (57200001) con el extracto | DW-05 | Informe y lote de conciliación | Días 1-7 |
| 3 | Revisar e importar lotes en ContaPlus | HUM-03 | Lotes importados | Días 5-9 |
| 4 | Mover lotes a importados | HUM-03 | Carpeta importados | — |
| 5 | Actualizar morosidad con los cobros | DW-06 | Morosidad al día | — |
| 6 | Informe al presidente | DW-09 | Informe PDF y borrador | Antes del día 10 |

Las partidas en 55500000 se explican una a una.

## Notas relacionadas
- [[SOP-02]]
- [[DW-05-contabilidad]]
- [[SK-CONCILIACION-BANCARIA]]
- [[04-plan-contable-comunidades]]
- [[SOP-06-cierre-ejercicio]]
