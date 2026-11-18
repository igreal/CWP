---
slug: resolucion-predicciones
nombre: Resolución de predicciones y track record
estado: prototipo
agentes:
- DW-14
flujo:
- Lista predicciones abiertas que vencen en 7 días
- Busca en el grafo el evento que las resuelve
- Propone la resolución (cumplida, fallida o anulada) con evidencia; HUM-02 aprueba
- El primer lunes de mes publica el track record en analisis.predicciones
done_when:
  vencidas_sin_resolver: 0
required_tools:
- predicciones_listar
- prediccion_resolver
- track_record
guardrails:
- Nunca resuelve sin evento.
- El historial no se maquilla.
---

# Resolución de predicciones y track record

1. Lista predicciones abiertas que vencen en 7 días
2. Busca en el grafo el evento que las resuelve
3. Propone la resolución (cumplida, fallida o anulada) con evidencia; HUM-02 aprueba
4. El primer lunes de mes publica el track record en analisis.predicciones

**Terminado cuando:** vencidas_sin_resolver = 0

**Guardarraíles:**
- Nunca resuelve sin evento.
- El historial no se maquilla.

## Notas relacionadas
- [[DW-14-predictor-calibracion]]
- [[redaccion-boletin]]
- [[registro-predicciones]]
- [[resolucion-entidades]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
