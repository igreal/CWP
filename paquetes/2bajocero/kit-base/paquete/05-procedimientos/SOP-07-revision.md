---
id: SOP-07
tipo: procedimiento
nombre: Revisión de calidad y cumplimiento
version: 2.0.0
estado: vigente
propietario: DW-05
aprobador: HUM-03
---

# [[SOP-07]] · Revisión de calidad y cumplimiento

Control previo a la publicación con derecho de veto.

| # | Paso | Quién | Skill | Salida | Plazo |
|---|---|---|---|---|---|
| 1 | Comprobar entregables y formatos | DW-05 | SK-REVISION-CALIDAD | Lista | — |
| 2 | Revisar cumplimiento: divulgaciones, programas, plataformas, derechos, seguridad | DW-05 | SK-REVISION-CUMPLIMIENTO | Checklist | — |
| 3 | Pedir verificación a DW-11 en los tipos que lo exigen | DW-05 | SK-VERIFICAR-HECHOS | verificacion.md | — |
| 4 | Revisar ortografía, estilo, estructura, SEO y marca | DW-05 | SK-REVISION-CALIDAD | Checklist | — |
| 5 | Escribir revision.md | DW-05 | SK-REVISION-CALIDAD | revision.md | — |
| 6 | Devolver con instrucciones o marcar Revisado y avisar a publicación | DW-05 | SK-DEVOLVER-PIEZA | Estado + mensaje | ≤ 24 h |
| 7 | Decisión de vetos y terceras revisiones (tope: 2 devoluciones por pieza) | HUM-03 | — | Decisión | 1 día |

DW-05 no ve imágenes: lo visual lo confirma quien aprueba la publicación.

**A quién se devuelve cada KO**

| Causa | Destinatario | Nota |
|---|---|---|
| Textos, SEO, divulgaciones, **duración del vídeo o del short** | DW-03 | La duración la marca la locución: se corrige el texto (palabras objetivo = palabras × 180 / duración; short × 30) y DW-04 regenera locución y montaje |
| Imágenes, miniaturas, rótulos, montaje | DW-04 | Nunca la duración |
| Enlaces rotos, productos agotados o descatalogados, programas | DW-08 | Busca sustituto y se lo pasa a DW-03 |

**Tope de devoluciones**: con 2 devoluciones, la tercera decisión es de HUM-03. CWP retiene en el bus cualquier tercera devolución de la misma pieza (guardarraíl `BUS_MAX_DEVOLUCIONES`).

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-DEVOLVER-PIEZA|SK-DEVOLVER-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-07-revision|SOP-07-revision]]
