---
slug: verificacion-procedencia
nombre: Verificación de procedencia
estado: prototipo
agentes:
- DW-23
flujo:
- Abre el boletín y, por cada elemento, cada evidencia citada
- Comprueba que la evidencia dice lo que el texto afirma y que la fecha encaja
- Comprueba que la probabilidad es coherente con la hipótesis o predicción
- Publica visto bueno o devolución con la lista de problemas
done_when:
  revision: publicada
required_tools:
- boletin_obtener
- eventos_consultar
- enviar_mensaje
guardrails:
- 'No reescribe: devuelve.'
---

# Verificación de procedencia

1. Abre el boletín y, por cada elemento, cada evidencia citada
2. Comprueba que la evidencia dice lo que el texto afirma y que la fecha encaja
3. Comprueba que la probabilidad es coherente con la hipótesis o predicción
4. Publica visto bueno o devolución con la lista de problemas

**Terminado cuando:** revision = publicada

**Guardarraíles:**
- No reescribe: devuelve.

## Notas relacionadas
- [[DW-23-verificador-procedencia]]
- [[alerta-flash]]
- [[registro-predicciones]]
- [[revision-cumplimiento]]
- [[KB-EST-01-guia-boletin]]
