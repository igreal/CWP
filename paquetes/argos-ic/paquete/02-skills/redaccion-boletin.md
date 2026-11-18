---
slug: redaccion-boletin
nombre: Redacción del boletín (salida principal)
estado: prototipo
agentes:
- DW-18
flujo:
- Consulta listas_obtener y elige la lista del encargo
- Ordena los elementos del analista por prioridad y relevancia para esa lista
- Escribe el resumen «En 60 segundos» (3–5 puntos) y los titulares
- Añade las predicciones nuevas y el track record
- Crea el borrador con boletin_preparar (contrato de KB-EST-01)
- Ejecuta boletin_verificar y corrige hasta «verificado»
- Publica en entrega.boletin para que DW-23 y DW-22 revisen
done_when:
  estado: verificado
  revision_procedencia: visto bueno de DW-23
  revision_cumplimiento: visto bueno de DW-22
required_tools:
- boletin_preparar
- boletin_verificar
- enviar_mensaje
guardrails:
- Nunca inventa evidencias.
- Nunca incluye datos personales.
- Lenguaje estimativo siempre con porcentaje.
---

# Redacción del boletín (salida principal)

1. Consulta listas_obtener y elige la lista del encargo
2. Ordena los elementos del analista por prioridad y relevancia para esa lista
3. Escribe el resumen «En 60 segundos» (3–5 puntos) y los titulares
4. Añade las predicciones nuevas y el track record
5. Crea el borrador con boletin_preparar (contrato de KB-EST-01)
6. Ejecuta boletin_verificar y corrige hasta «verificado»
7. Publica en entrega.boletin para que DW-23 y DW-22 revisen

**Terminado cuando:** estado = verificado; revision_procedencia = visto bueno de DW-23; revision_cumplimiento = visto bueno de DW-22

**Guardarraíles:**
- Nunca inventa evidencias.
- Nunca incluye datos personales.
- Lenguaje estimativo siempre con porcentaje.

## Notas relacionadas
- [[DW-18-editor-jefe-boletin]]
- [[DW-22-cumplimiento-fuentes]]
- [[DW-23-verificador-procedencia]]
- [[deep-dive-trimestral]]
- [[envio-boletin]]
- [[resolucion-predicciones]]
- [[KB-EST-01-guia-boletin]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
