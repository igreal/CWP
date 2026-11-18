---
slug: envio-boletin
nombre: Envío del boletín
estado: prototipo
agentes:
- DW-18
- DW-19
flujo:
- Comprueba el visto bueno de DW-23 y DW-22 en el canal
- Envía la prueba a revisores (boletin_enviar_prueba, requiere aprobación)
- 'Solicita el envío definitivo (boletin_enviar): CWP pide la aprobación a HUM-01'
- Tras el envío, comunica el resultado (enviados, errores) en entrega.boletin y notifica a HUM-01
done_when:
  estado: enviado
  errores_envio: 0
required_tools:
- boletin_enviar_prueba
- boletin_enviar
- notificar_usuario
guardrails:
- Nunca envía un boletín no verificado.
- Nunca cambia la lista para evitar una aprobación.
---

# Envío del boletín

1. Comprueba el visto bueno de DW-23 y DW-22 en el canal
2. Envía la prueba a revisores (boletin_enviar_prueba, requiere aprobación)
3. Solicita el envío definitivo (boletin_enviar): CWP pide la aprobación a HUM-01
4. Tras el envío, comunica el resultado (enviados, errores) en entrega.boletin y notifica a HUM-01

**Terminado cuando:** estado = enviado; errores_envio = 0

**Guardarraíles:**
- Nunca envía un boletín no verificado.
- Nunca cambia la lista para evitar una aprobación.

## Notas relacionadas
- [[DW-18-editor-jefe-boletin]]
- [[DW-19-alertas-flash]]
- [[DW-22-cumplimiento-fuentes]]
- [[DW-23-verificador-procedencia]]
- [[alerta-flash]]
- [[coordinacion-ciclo-inteligencia]]
- [[redaccion-boletin]]
- [[paquetes/argos-ic/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
