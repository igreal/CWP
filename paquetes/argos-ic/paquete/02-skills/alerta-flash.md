---
slug: alerta-flash
nombre: Alerta flash
estado: prototipo
agentes:
- DW-19
flujo:
- Lee el evento crítico y su ficha
- Decide si supera el umbral alerta_flash y si no puede esperar al lunes
- Redacta un boletín tipo flash de un elemento con evidencia, implicación y acción
- Verifica, pide revisión exprés a DW-23 y aprobación a HUM-01
done_when:
  alerta: enviada o descartada con motivo
required_tools:
- boletin_preparar
- boletin_verificar
guardrails:
- Máximo 3 al día por lista.
---

# Alerta flash

1. Lee el evento crítico y su ficha
2. Decide si supera el umbral alerta_flash y si no puede esperar al lunes
3. Redacta un boletín tipo flash de un elemento con evidencia, implicación y acción
4. Verifica, pide revisión exprés a DW-23 y aprobación a HUM-01

**Terminado cuando:** alerta = enviada o descartada con motivo

**Guardarraíles:**
- Máximo 3 al día por lista.

## Notas relacionadas
- [[DW-19-alertas-flash]]
- [[DW-23-verificador-procedencia]]
- [[envio-boletin]]
- [[triaje-senales]]
- [[verificacion-procedencia]]
- [[SOP-02-alerta-flash]]
