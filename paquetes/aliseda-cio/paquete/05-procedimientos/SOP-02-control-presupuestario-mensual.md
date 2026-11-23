---
id: SOP-02
tipo: procedimiento
nombre: Control presupuestario (semanal y mensual)
version: 1.0.0
estado: vigente
propietario: DW-02
aprobador: HUM-01
---

# [[SOP-02]] · Control presupuestario (semanal y mensual)

| # | Paso | Quién | Salida | Plazo |
|---|---|---|---|---|
| 1 | Leer pestaña Presupuesto (capítulos, partidas, real, comprometido) | DW-02 | Base de cálculo | Lunes 09:00 / día 1-3 del mes |
| 2 | Costes Azure (azure_costes si activo; si no, pestaña Costes_Azure con su fecha) | DW-02 | Gasto cloud | Mismo día |
| 3 | Ejecución ION desde pestaña Ejecucion_ION o Excel exportado (citando fecha) | DW-02 | Certificaciones y desviación | Mismo día |
| 4 | Licencias: consumidas vs contratadas, renovaciones ≤ 60 días | DW-02 | Estado de licencias | Mismo día |
| 5 | Aplicar umbrales verde/ámbar/rojo (KB-PRESUPUESTO) | DW-02 | Semáforo por partida | Mismo día |
| 6 | Redactar informe de desviaciones (SK-DESVIACIONES-PRESUPUESTO) | DW-02 | Informe en borrador | Mismo día |
| 7 | Umbral rojo → aviso inmediato (desviacion_roja) | DW-02 | Alerta | Inmediato |
| 8 | Revisar informe y decidir acciones correctivas | HUM-01 | Decisiones | Semanal/mensual |
| 9 | Registrar decisiones y actualizar seguimiento | DW-02 | Cuaderno actualizado | Tras decisión |

## Notas relacionadas
- [[SK-DESVIACIONES-PRESUPUESTO]]
- [[KB-PRESUPUESTO]]
- [[KB-CONTRATOS]]
- [[MCP-AZURE]]
- [[DW-02-finops-presupuesto]]
