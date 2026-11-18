---
slug: ach-hipotesis
nombre: Análisis de hipótesis competitivas (ACH)
estado: prototipo
agentes:
- DW-12
flujo:
- Formula la pregunta en términos verificables
- Genera ≥ 3 hipótesis, incluida «nada cambia / es ruido»
- Clasifica cada evidencia relevante como a favor o en contra de cada hipótesis
- Registra la matriz (hipotesis_registrar); el servidor puntúa
- Pide al abogado del diablo (DW-13) objeciones
- Si la conclusión es accionable, propone una predicción verificable con probabilidad
done_when:
  hipotesis: registrada con ≥ 3 alternativas
  objeciones: respondidas
required_tools:
- hipotesis_registrar
- enviar_mensaje
guardrails:
- La alternativa ganadora es la menos refutada, no la más bonita.
---

# Análisis de hipótesis competitivas (ACH)

1. Formula la pregunta en términos verificables
2. Genera ≥ 3 hipótesis, incluida «nada cambia / es ruido»
3. Clasifica cada evidencia relevante como a favor o en contra de cada hipótesis
4. Registra la matriz (hipotesis_registrar); el servidor puntúa
5. Pide al abogado del diablo (DW-13) objeciones
6. Si la conclusión es accionable, propone una predicción verificable con probabilidad

**Terminado cuando:** hipotesis = registrada con ≥ 3 alternativas; objeciones = respondidas

**Guardarraíles:**
- La alternativa ganadora es la menos refutada, no la más bonita.

## Notas relacionadas
- [[DW-12-analista-hipotesis]]
- [[DW-13-abogado-del-diablo]]
- [[red-team-analisis]]
- [[registro-predicciones]]
- [[KB-MET-01-metodo-inteligencia]]
- [[SOP-05-hip-tesis-y-predicciones]]
