---
id: KB-PLAN-CONTABLE
tipo: conocimiento-global
nombre: Plan contable de las comunidades y criterios de contabilización
version: 1.0.0
estado: vigente
ambito: DW-05, DW-06, DW-09 (obligatorio)
---

# Plan contable de las comunidades (ContaPlus, subcuentas de 8 dígitos)

Cada comunidad es una **empresa** de ContaPlus (código en la columna «Empresa ContaPlus» del registro). Las comunidades no son sujetos pasivos del IVA en su actividad ordinaria: **el IVA soportado es mayor gasto** y se contabiliza junto con la base.

## Subcuentas estándar

| Subcuenta | Título | Uso |
|---|---|---|
| 10100000 | Fondo de reserva (art. 9.1.f LPH) | Dotación y aplicación del fondo |
| 12900000 | Resultado del ejercicio | Cierre |
| 400000nn | Proveedor nn | Una por proveedor (ver pestaña Proveedores, columna «Subcuenta ContaPlus») |
| 430ccnnn | Propietario (cc = nº de comunidad, nnn = orden de la propiedad) | Una por propiedad; título «<propiedad> <titular>» |
| 47510000 | H.P. acreedora por retenciones IRPF | Retenciones a profesionales y trabajo (modelo 111) |
| 55500000 | Partidas pendientes de aplicación | Cobros sin identificar; se revisa cada mes |
| 57200001 | Banco · cuenta corriente | Cuenta operativa |
| 57200002 | Banco · cuenta fondo de reserva | Si el fondo está en cuenta separada |
| 62200000 | Reparaciones y conservación | Fontanería, albañilería, cerrajería, pintura |
| 62210000 | Mantenimiento de ascensor | Cuota de la empresa conservadora e inspecciones |
| 62220000 | Mantenimiento contra incendios | Extintores, BIE, alumbrado de emergencia |
| 62300000 | Honorarios de administración | Honorarios del despacho y otros profesionales |
| 62500000 | Primas de seguros | Póliza del edificio |
| 62600000 | Servicios bancarios | Comisiones, devoluciones de recibos |
| 62800000 | Suministro eléctrico zonas comunes | Luz |
| 62810000 | Suministro de agua | Agua comunitaria |
| 62900000 | Limpieza | Empresa de limpieza |
| 70500000 | Cuotas ordinarias | Emisión de recibos |
| 70510000 | Derramas extraordinarias | Derramas aprobadas en junta |
| 76900000 | Ingresos financieros | Intereses |

Si falta una subcuenta (proveedor nuevo, propietario nuevo), **no se inventa**: DW-05 pide a HUM-03 que la dé de alta en ContaPlus con el código propuesto y espera.

## Asientos tipo

| Operación | Debe | Haber | Documento |
|---|---|---|---|
| Emisión de cuotas del mes | 430… de cada propietario (cuota × coeficiente) | 70500000 | `RECmm` |
| Cobro de recibo | 57200001 | 430… | `RECmm` |
| Devolución de recibo | 430… (importe) y 62600000 (comisión) | 57200001 | `DEVmm` |
| Factura de proveedor | 62xxxxxx (base + IVA) | 400000nn (total) | nº de factura |
| Factura de profesional persona física con retención | 62300000 (base + IVA) | 400000nn (total − retención) y 47510000 (retención) | nº de factura |
| Pago a proveedor | 400000nn | 57200001 | nº de factura |
| Derrama aprobada | 430… de cada propietario | 70510000 | `DERaaaa-nn` |
| Dotación al fondo de reserva | 57200002 | 57200001 (traspaso) | `FRaaaa` |
| Cobro sin identificar | 57200001 | 55500000 | referencia bancaria |

## Reglas de contabilización (DW-05)

1. Fecha del asiento: fecha de la factura (gastos) o del movimiento bancario (cobros y pagos).
2. Concepto ≤ 25 caracteres, sin datos personales innecesarios: «Fontanería portal 03/26», «Cobro recibo 3B 09/26».
3. Documento ≤ 10 caracteres: nº de factura o referencia.
4. Se valida con `contaplus_validar_asientos` y solo después se genera el lote con `contaplus_preparar_enlace`. Un lote por comunidad y por tipo (facturas del mes, conciliación, cuotas).
5. Antes de contabilizar una factura, se busca con `contaplus_buscar_apuntes` (importe y documento) para no duplicarla.
6. Los lotes quedan **pendientes**; HUM-03 los importa. Hasta que estén importados, ContaPlus no refleja esos apuntes: tenerlo en cuenta al informar saldos.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[DW-06-recibos-morosidad]]
- [[DW-09-informes-cierre]]
- [[SK-ASIENTOS-CONTAPLUS]]
- [[SK-CONTABILIZAR-FACTURA]]
- [[paquetes/fincas/paquete/04-conocimiento/01-glosario|01-glosario]]
- [[05-fiscalidad-comunidades]]
