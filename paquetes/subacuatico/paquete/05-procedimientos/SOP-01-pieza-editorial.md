---
id: SOP-01
tipo: procedimiento
nombre: Producción de pieza editorial (artículo, ficha, guía)
version: 1.0.0
estado: borrador
propietario: DW-00
aprobador: HUM-03
---

# [[SOP-01]] · Pieza editorial

| # | Paso | Quién | Salida | Plazo orientativo |
|---|---|---|---|---|
| 1 | Brief desde el plan editorial | DW-01 | `brief.aprobado` (HUM-03) | D-10 |
| 2 | Planificación de etapas y fechas | DW-00 | Pieza planificada | D-10 |
| 3 | Dossier con fuentes | DW-02 | `investigacion.lista` | D-8 |
| 4 | Redacción + SEO + peticiones visuales | DW-03 | `texto.borrador` | D-6 |
| 5 | Visuales: reutilizar del DAM → foto real con licencia → sintético si procede | DW-15 / DW-05 | Candidatos | D-5 |
| 6 | QA visual | DW-16 | `qa.superado` | D-4 |
| 7 | Verificación factual, especies, seguridad, ambiental | DW-04 (+ HUM-06 si procede) | `verificacion.superada` | D-4 |
| 8 | Transparencia, derechos, publicidad, procedencia | DW-09 | `cumplimiento.superado` + activos marcados | D-3 |
| 9 | Aprobación editorial (queda documentada la revisión humana) | HUM-03 | `aprobacion.concedida` | D-2 |
| 10 | Localización | DW-08 | Versiones | D-1 |
| 11 | Publicación web + redes + newsletter | DW-10 | `pieza.publicada` | D |
| 12 | Medición a 7 y 30 días; propuesta de actualización | DW-11 / DW-01 | Informe | D+30 |

**Reglas**: un veto en 7 u 8 vuelve al paso 4 o 5. Fichas con datos variables: revisión anual programada por DW-02.

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[DW-00-coordinador-produccion]]
- [[00-ontologia]]
- [[SOP-02-pieza-visual-sintetica]]
- [[SOP-03-video]]
