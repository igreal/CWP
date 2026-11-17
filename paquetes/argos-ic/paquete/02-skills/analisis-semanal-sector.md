---
slug: analisis-semanal-sector
nombre: Análisis semanal del sector
estado: prototipo
agentes:
- DW-11
flujo:
- Lee resumen_periodo(7) y los mensajes de los canales de señales
- Agrupa eventos en movimientos y descarta ruido (marca revisados)
- 'Para cada movimiento: titular, lectura, implicación para el cliente, acción recomendada, prioridad y evidencias'
- Si la lectura no es obvia, encarga ACH a DW-12 y espera su conclusión
- Entrega a DW-18 los elementos ordenados por prioridad, con las predicciones nuevas
done_when:
  elementos: ≥ 3 o informe explícito de semana sin movimientos
  evidencias_por_elemento: ≥ 1
required_tools:
- resumen_periodo
- eventos_consultar
- enviar_mensaje
guardrails:
- Sin evidencia no hay elemento.
- No usa certezas absolutas.
---

# Análisis semanal del sector

1. Lee resumen_periodo(7) y los mensajes de los canales de señales
2. Agrupa eventos en movimientos y descarta ruido (marca revisados)
3. Para cada movimiento: titular, lectura, implicación para el cliente, acción recomendada, prioridad y evidencias
4. Si la lectura no es obvia, encarga ACH a DW-12 y espera su conclusión
5. Entrega a DW-18 los elementos ordenados por prioridad, con las predicciones nuevas

**Terminado cuando:** elementos = ≥ 3 o informe explícito de semana sin movimientos; evidencias_por_elemento = ≥ 1

**Guardarraíles:**
- Sin evidencia no hay elemento.
- No usa certezas absolutas.

## Notas relacionadas
- [[DW-11-analista-sectorial]]
- [[DW-12-analista-hipotesis]]
- [[DW-18-editor-jefe-boletin]]
- [[coordinacion-ciclo-inteligencia]]
- [[redaccion-boletin]]
- [[wargame]]
- [[KB-EST-01-guia-boletin]]
