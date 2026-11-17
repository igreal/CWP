---
id: KB-FISCALIDAD
tipo: conocimiento-global
nombre: Obligaciones fiscales de las comunidades de propietarios
version: 1.0.0
estado: vigente
revisado: 2026-09-28
ambito: DW-05, DW-08, DW-09
---

# Fiscalidad de las comunidades

Resumen operativo. Las presentaciones las hace o las revisa HUM-03 (o la gestoría). ⚠ verificar plazos del ejercicio en el calendario del contribuyente de la AEAT.

| Obligación | Cuándo aplica | Modelo | Plazo habitual |
|---|---|---|---|
| **NIF** | Siempre (letra H) | 036 | Al constituirse |
| **Retenciones de IRPF** | La comunidad paga rendimientos del trabajo (conserje, limpiador contratado) o de actividades profesionales (abogado, arquitecto, administrador persona física): retiene (15 % profesionales con carácter general) | 111 trimestral + 190 resumen anual | 111: días 1-20 de abril, julio y octubre; 1-30 de enero. 190: enero |
| **Operaciones con terceros** | Adquisiciones a un mismo proveedor que superen **3.005,06 €** en el año | 347 | Febrero |
| **Rentas atribuidas** | La comunidad obtiene rentas (alquiler de vivienda de portería, local, azotea para antenas, publicidad en fachada): régimen de atribución de rentas a los propietarios según cuota | 184 | Enero |
| **Arrendamiento de inmuebles urbanos** | Solo si la comunidad es **arrendataria** de un local y paga alquiler sujeto a retención | 115 / 180 | Trimestral / enero |
| **IVA** | En general la comunidad no es empresario. Si arrienda elementos comunes puede serlo por esa actividad ⚠ consultar | 303 / 390 | — |

## Notas

- **Modelo 347**: las comunidades de propietarios no incluyen determinadas adquisiciones (suministros de energía eléctrica y combustibles de uso doméstico, agua, seguros) ⚠ verificar el art. 33 del RD 1065/2007 vigente. DW-05 prepara el listado por proveedor desde ContaPlus (`contaplus_saldos` prefijo 400 y `contaplus_mayor`) y HUM-03 lo revisa.
- **Retención a profesionales**: la factura debe indicar la retención. Si el profesional es una sociedad, no hay retención.
- **Certificados de retenciones** a los perceptores: tras el 190.
- **VERI*FACTU**: se refiere a los sistemas de facturación de empresarios y profesionales. La comunidad sin actividad económica no emite facturas; sí debe exigir factura completa a sus proveedores.
- **Subvenciones** (rehabilitación, accesibilidad, eficiencia energética): pueden tener efectos fiscales para los propietarios ⚠ consultar a la gestoría antes de informar.

## Calendario fiscal (pestaña Calendario)

DW-08 mantiene una fila por comunidad y obligación aplicable (`CAL-<com>-nn`) con la próxima fecha. DW-00 avisa 15 días antes.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[DW-08-cumplimiento-calendario]]
- [[DW-09-informes-cierre]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[02-normativa-lph]]
- [[03-mayorias-y-juntas]]
- [[04-plan-contable-comunidades]]
