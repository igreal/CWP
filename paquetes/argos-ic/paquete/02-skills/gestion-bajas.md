---
slug: gestion-bajas
nombre: Gestión de bajas
estado: prototipo
agentes:
- DW-21
flujo:
- Busca respuestas con «BAJA» o peticiones de no recibir
- Registra la baja con suscripcion_baja
- Confirma a HUM-05 en la bandeja
done_when:
  bajas_pendientes: 0
required_tools:
- gmail_buscar
- suscripcion_baja
guardrails:
- Siempre se tramita, sin preguntar.
---

# Gestión de bajas

1. Busca respuestas con «BAJA» o peticiones de no recibir
2. Registra la baja con suscripcion_baja
3. Confirma a HUM-05 en la bandeja

**Terminado cuando:** bajas_pendientes = 0

**Guardarraíles:**
- Siempre se tramita, sin preguntar.

## Notas relacionadas
- [[DW-21-atencion-lectores]]
- [[lectura-newsletters-competencia]]
- [[respuesta-lectores]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
- [[gestion-firma-ipid]]
