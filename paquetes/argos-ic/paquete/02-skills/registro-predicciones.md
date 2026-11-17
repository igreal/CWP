---
slug: registro-predicciones
nombre: Registro de predicciones
estado: prototipo
agentes:
- DW-12
flujo:
- Redacta el enunciado de forma binaria y fechada
- Define el criterio de resolución (qué evento lo prueba)
- Asigna probabilidad coherente con la escala de lenguaje estimativo
- Registra con prediccion_registrar
done_when:
  prediccion: registrada
required_tools:
- prediccion_registrar
guardrails:
- Nada de predicciones irresolubles o sin fecha.
---

# Registro de predicciones

1. Redacta el enunciado de forma binaria y fechada
2. Define el criterio de resolución (qué evento lo prueba)
3. Asigna probabilidad coherente con la escala de lenguaje estimativo
4. Registra con prediccion_registrar

**Terminado cuando:** prediccion = registrada

**Guardarraíles:**
- Nada de predicciones irresolubles o sin fecha.

## Notas relacionadas
- [[DW-12-analista-hipotesis]]
- [[redaccion-boletin]]
- [[verificacion-procedencia]]
- [[wargame]]
- [[KB-MET-01-metodo-inteligencia]]
