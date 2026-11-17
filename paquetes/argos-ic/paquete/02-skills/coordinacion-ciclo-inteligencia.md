---
slug: coordinacion-ciclo-inteligencia
nombre: Coordinación del ciclo de inteligencia
estado: prototipo
agentes:
- DW-00
flujo:
- Consulta resumen_periodo(1) y el resultado de los barridos de la noche
- Si algún barrido tiene errores, avisa a DW-10 por el bus
- Los viernes abre el expediente «Boletín semana N» y delega en DW-11 el análisis
- El domingo comprueba que el borrador está verificado; si no, avisa a HUM-01
- Cierra el expediente cuando DW-18 confirma el envío
done_when:
  boletin_semanal: enviado o devuelto por HUM-01 con motivo
  errores_abiertos: 0
required_tools:
- resumen_periodo
- boletines_listar
- delegar_trabajo
- notificar_usuario
guardrails:
- No redacta ni envía boletines.
---

# Coordinación del ciclo de inteligencia

1. Consulta resumen_periodo(1) y el resultado de los barridos de la noche
2. Si algún barrido tiene errores, avisa a DW-10 por el bus
3. Los viernes abre el expediente «Boletín semana N» y delega en DW-11 el análisis
4. El domingo comprueba que el borrador está verificado; si no, avisa a HUM-01
5. Cierra el expediente cuando DW-18 confirma el envío

**Terminado cuando:** boletin_semanal = enviado o devuelto por HUM-01 con motivo; errores_abiertos = 0

**Guardarraíles:**
- No redacta ni envía boletines.

## Notas relacionadas
- [[DW-00-coordinador-inteligencia]]
- [[DW-10-calidad-dato]]
- [[DW-11-analista-sectorial]]
- [[DW-18-editor-jefe-boletin]]
- [[analisis-semanal-sector]]
- [[barrido-fuente]]
- [[envio-boletin]]
- [[respuesta-lectores]]
