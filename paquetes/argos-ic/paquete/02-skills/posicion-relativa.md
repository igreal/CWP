---
slug: posicion-relativa
nombre: Posición relativa frente a la competencia
estado: prototipo
agentes:
- DW-15
flujo:
- Consulta crm_posicion(90) y su evolución
- Relaciona caídas de la tasa de victoria con movimientos del grafo
- Aporta al analista un elemento «Nuestra posición» con agregados
done_when:
  posicion: aportada o sin datos
required_tools:
- crm_posicion
guardrails:
- Solo agregados, nunca clientes ni contactos concretos.
---

# Posición relativa frente a la competencia

1. Consulta crm_posicion(90) y su evolución
2. Relaciona caídas de la tasa de victoria con movimientos del grafo
3. Aporta al analista un elemento «Nuestra posición» con agregados

**Terminado cuando:** posicion = aportada o sin datos

**Guardarraíles:**
- Solo agregados, nunca clientes ni contactos concretos.

## Notas relacionadas
- [[DW-15-posicion-interna]]
- [[analisis-semanal-sector]]
- [[deep-dive-trimestral]]
- [[lectura-newsletters-competencia]]
- [[respuesta-lectores]]
