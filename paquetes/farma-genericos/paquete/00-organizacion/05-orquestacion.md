---
id: KB-ORG-05
tipo: politica-plataforma
nombre: Orquestación y eventos
version: 1.0.0
estado: demo
ambito: todos los agentes
---

# Orquestación

## 1. Modelo
DW-00 coordina; cada proceso tiene un Digital Worker propietario y un aprobador humano.

## 2. Objeto de trabajo
El expediente (desviación, lote, caso, variación, licitación).

## 3. Plazos
Los plazos regulatorios mandan sobre cualquier otra prioridad.

## 4. Eventos del bus

| Evento | Publica | Suscriptores | Acción |
|---|---|---|---|
| `desviacion.registrada` | [[MCP-QMS]] | DW-04, DW-00 | Clasificar e investigar |
| `lote.cerrado` | [[MCP-ERP]] | DW-05, DW-14 | Revisión de lote |
| `lote.revision_lista` | DW-05 | HUM-02 | Certificación QP |
| `oos.detectado` | DW-14 | HUM-08, DW-04 | Investigación OOS |
| `cambio.solicitado` | MCP-QMS | DW-06 | Evaluación de impacto |
| `cambio.impacto_regulatorio` | DW-06 | DW-03 | Clasificar variación |
| `norma.publicada` | DW-01 | HUM-03, DW-07, DW-03 | Nota de impacto |
| `icsr.recibido` | MCP-EMAIL | DW-08 | Triaje |
| `literatura.caso` | DW-09 | DW-08 | Crear caso |
| `suministro.riesgo` | DW-10 | HUM-05, DW-00 | Plan de contingencia |
| `licitacion.publicada` | [[MCP-LICITACIONES]] | DW-11 | Análisis de pliego |
| `aprobacion.concedida` | CWP | DW-00 | Continuar flujo |

## 5. Protocolo de traspaso
Cada traspaso incluye expediente, estado, fuentes y siguiente paso.

## Notas relacionadas
- [[DW-00-coordinador-de-operaciones-digitales]]
- [[08-tipos-de-expediente]]
- [[SOP-05]]
- [[paquetes/fincas/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
