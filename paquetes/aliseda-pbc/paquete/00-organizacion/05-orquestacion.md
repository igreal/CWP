---
id: KB-ORG-05
tipo: conocimiento-global
nombre: Orquestación y derivaciones
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Orquestación

## Flujo de una propuesta ([[SOP-02]])

1. **Entrada**: comunicación de negocio clasificada por DW-01, lote de operaciones (Excel) en la carpeta del área o encargo directo.
2. **Admisión (DW-02)**: identificación formal, titular real, checklist documental (Anexo II), clasificación de riesgo del cliente (EBR).
3. **Screening (DW-03)**: cribado de intervinientes contra listas de sanciones, terrorismo, PRP y jurisdicciones; alertas gestionadas o escaladas.
4. **Análisis (DW-04)**: tipologías de la línea, medio de pago, scoring de la operación y dictamen propuesto (aceptada · pendiente_documentacion · rechazada) registrado con `pbc_registro`.
5. **Decisión**: HUM-03 aprueba el dictamen (riesgo alto/PRP: HUM-01 y/o HUM-02). El rechazo lo comunica una persona, nunca el agente.
6. **Si hay sospecha**: DW-05 abre examen especial ([[SOP-04]]) con secreto reforzado.

## Flujo de alerta sospechosa (SOP-04)

detección (DW-01 correo, DW-03 screening, DW-04 propuesta, empleado, requerimiento SEPBLAC) → apertura de examen por HUM-04 → DW-05 analiza y propone trámite → valoración humana → si hay indicios, el Representante comunica al SEPBLAC → posible abstención.

## A quién deriva cada agente

| Quien detecta | Deriva a | Cuándo |
|---|---|---|
| DW-01 | DW-02 | Solicitud de admisión o documentación de cliente |
| DW-01 | DW-03 | Comunicación sobre listas, sanciones o PRP |
| DW-01 | DW-05 | Comunicación interna de sospecha, requerimiento SEPBLAC/autoridad |
| DW-01 | DW-08 | Consulta de procedimiento de negocio o agente |
| DW-01 | DW-06 | Alta/homologación de API, GCI, proveedor o empleado |
| DW-02 | DW-03 | Todo interviniente antes de proponer admisión |
| DW-02 | DW-05 | Negativa a identificarse, titular real no identificable |
| DW-03 | DW-05 | Coincidencia confirmada o indudable en listas |
| DW-04 | DW-05 | Tipología de sospecha en la operación analizada |
| DW-06 | DW-03 | Screening de terceros antes de homologar |
| Todos | DW-00 | Bloqueos, colas, prioridades |
| Todos | Su HUM | Toda salida que requiere aprobación |

## Colas y prioridades

- **Urgente** (inmediato): requerimiento de SEPBLAC/autoridad, sospecha de operación en curso, positivo de screening en operación a ejecutar hoy.
- **Estándar** (1-2 días hábiles): propuestas, admisiones, alertas de screening, consultas de negocio.
- **Periódico**: cribado periódico de intervinientes, informes, calendario de obligaciones.

DW-00 vigila las colas, reasigna y avisa a HUM-02 de los atascos.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[SOP-02-admision-y-propuesta]]
- [[SOP-04-examen-especial]]
