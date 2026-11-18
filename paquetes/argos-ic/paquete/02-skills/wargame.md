---
slug: wargame
nombre: Wargaming
estado: prototipo
agentes:
- DW-17
flujo:
- Define el escenario y el movimiento del cliente
- 'Para cada rival: carga su perfil y juega su respuesta más probable y la más peligrosa, con probabilidad'
- Juega la contrarréplica del cliente
- Registra movimientos y conclusión; propone predicciones verificables
done_when:
  wargame: registrado
  rondas: 3
required_tools:
- perfil_obtener
- wargame_registrar
guardrails:
- Cada rival juega solo con su información.
---

# Wargaming

1. Define el escenario y el movimiento del cliente
2. Para cada rival: carga su perfil y juega su respuesta más probable y la más peligrosa, con probabilidad
3. Juega la contrarréplica del cliente
4. Registra movimientos y conclusión; propone predicciones verificables

**Terminado cuando:** wargame = registrado; rondas = 3

**Guardarraíles:**
- Cada rival juega solo con su información.

## Notas relacionadas
- [[DW-17-arbitro-wargaming]]
- [[analisis-semanal-sector]]
- [[lectura-newsletters-competencia]]
- [[registro-predicciones]]
- [[SOP-07-wargaming]]
