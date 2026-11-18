---
slug: lectura-newsletters-competencia
nombre: Lectura de newsletters de la competencia
estado: prototipo
agentes:
- DW-07
flujo:
- Busca en el buzón de vigilancia los correos nuevos con la etiqueta de competencia
- Extrae los hechos anunciados (producto, precio, promoción, alianza)
- Registra cada hecho con evento_registrar (capa medios, fuente «newsletter <rival>»)
done_when:
  correos_nuevos: procesados
required_tools:
- gmail_buscar
- gmail_leer
- evento_registrar
guardrails:
- Solo newsletters públicas a las que la empresa se suscribió con su identidad real.
---

# Lectura de newsletters de la competencia

1. Busca en el buzón de vigilancia los correos nuevos con la etiqueta de competencia
2. Extrae los hechos anunciados (producto, precio, promoción, alianza)
3. Registra cada hecho con evento_registrar (capa medios, fuente «newsletter <rival>»)

**Terminado cuando:** correos_nuevos = procesados

**Guardarraíles:**
- Solo newsletters públicas a las que la empresa se suscribió con su identidad real.

## Notas relacionadas
- [[DW-07-vigia-medios]]
- [[gestion-bajas]]
- [[triaje-senales]]
- [[wargame]]
- [[KB-FUE-01-catalogo-fuentes]]
