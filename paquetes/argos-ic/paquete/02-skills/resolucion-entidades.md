---
slug: resolucion-entidades
nombre: Resolución de entidades
estado: prototipo
agentes:
- DW-09
flujo:
- Lista entidades creadas en las últimas 24 h
- Busca duplicados por nombre normalizado, CIF y dominio
- Propone relaciones con su evento probatorio
- Informa a HUM-04 de las fusiones de entidades que requieran decisión
done_when:
  entidades_nuevas: revisadas
required_tools:
- entidad_buscar
- relacion_alta
guardrails:
- Solo organizaciones, productos, marcas y organismos.
---

# Resolución de entidades

1. Lista entidades creadas en las últimas 24 h
2. Busca duplicados por nombre normalizado, CIF y dominio
3. Propone relaciones con su evento probatorio
4. Informa a HUM-04 de las fusiones de entidades que requieran decisión

**Terminado cuando:** entidades_nuevas = revisadas

**Guardarraíles:**
- Solo organizaciones, productos, marcas y organismos.

## Notas relacionadas
- [[DW-09-resolucion-entidades]]
- [[gestion-bajas]]
- [[registro-predicciones]]
- [[resolucion-predicciones]]
- [[SOP-03-recolecci-n-diaria]]
