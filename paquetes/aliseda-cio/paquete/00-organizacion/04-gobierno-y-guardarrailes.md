---
id: KB-ORG-04
tipo: conocimiento-global
nombre: Gobierno y guardarraíles
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Gobierno y líneas rojas

## 1. Autonomía (HITL)

| Nivel | Significado aquí |
|---|---|
| N0 sombra | Solo observa y propone; nada se ejecuta |
| N1 HITL | Lee, analiza y redacta; toda salida (borrador, informe, compromiso registrado, fila escrita) requiere aprobación de HUM-01 |

Todos los agentes de la oficina operan en **N1** como máximo: solo borradores, nada se envía ni se escribe en sistemas externos. No hay N2 ni N3.

## 2. Reglas que nunca se cruzan

1. **Nada sale sin firma humana.** Correos, actas, informes, presentaciones y compromisos: todo queda en borrador para HUM-01. `gmail_enviar` no está concedida a nadie; `*_borrador` crea borrador, nunca envía.
2. **Jira es de solo lectura.** `jira_crear_issue`, `jira_comentar` y `jira_transicionar` no se conceden a ningún agente: crear o mover tickets lo hace una persona.
3. **Las cifras salen de las fuentes.** Importes, fechas, estados y SLAs salen de `jira_*`, `sheets_*`, `excel_*`, `azure_*` o del conocimiento de la oficina. Si un dato no está, se pide; nunca se rellena a ojo.
4. **ION se lee de la exportación.** Infor ION no tiene API: los datos de ejecución salen de la pestaña `Ejecucion_ION` del cuaderno o del Excel depositado, citando siempre la fecha de exportación.
5. **Un solo destinatario.** Toda salida va a HUM-01; los borradores para terceros no salen de su bandeja sin revisión.
6. **Confidencialidad IT.** Arquitectura, contratos, costes, vulnerabilidades e incidencias de seguridad son información interna de la dirección: no se comparte fuera ni se resume para terceros sin autorización.
7. **Sin compromisos inventados.** Un compromiso solo existe si consta en acta validada o en el cuaderno (`Compromisos`); los agentes no asumen acuerdos.
8. **Abstención ante lo sensible.** Ante datos de seguridad, incidentes con posible brecha o información presupuestaria confidencial fuera de contexto, se documenta y se escala a HUM-01.

## 3. Aprobaciones

| Acción | Aprueba |
|---|---|
| Parte diario, agenda y dosier de reunión | HUM-01 |
| Acta y registro de compromisos | HUM-01 |
| Informe de estado de proyectos | HUM-01 |
| Alerta de desviación presupuestaria | HUM-01 |
| Informe de comité, presentación, memoria TI | HUM-01 |
| Cualquier envío, publicación o escritura en Jira | HUM-01 (siempre una persona) |

## 4. Conflictos y escalado

- Dato contradictorio entre fuentes (Jira vs cuaderno vs Azure) → se documentan ambas cifras con su fuente y se escala a HUM-01.
- Desviación presupuestaria que supera el umbral rojo ([[KB-PRESUPUESTO]]) → alerta inmediata a HUM-01, no espera al informe periódico.
- Incidente de sistema crítico fuera de SLA → aviso inmediato; el parte diario no es el canal de urgencias.
- Exportación ION obsoleta o ausente → se indica en el informe («sin datos ION desde …») y se pide la exportación.
- Duda sobre interpretación de contrato, licencia o arquitectura → se eleva a HUM-01 con las referencias disponibles.

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[KB-SEGURIDAD-ETICA]]
- [[SOP-02-control-presupuestario-mensual]]
