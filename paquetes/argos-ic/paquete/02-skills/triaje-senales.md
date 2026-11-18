---
slug: triaje-senales
nombre: Triaje de señales
estado: prototipo
agentes:
- DW-01
- DW-02
- DW-03
- DW-04
- DW-05
- DW-06
- DW-07
- DW-08
flujo:
- Describe el evento en una línea de negocio (qué cambió, quién, cuándo)
- Publica en su canal senales.<capa> con el id del evento
- Si la relevancia ≥ umbral alerta_flash o el hecho es un acto corporativo mayor (fusión, concurso, entrada en el mercado del cliente), publica también en senales.criticas
done_when:
  eventos_relevantes: publicados en el canal
required_tools:
- enviar_mensaje
guardrails:
- Describe hechos, no intenciones.
---

# Triaje de señales

1. Describe el evento en una línea de negocio (qué cambió, quién, cuándo)
2. Publica en su canal senales.<capa> con el id del evento
3. Si la relevancia ≥ umbral alerta_flash o el hecho es un acto corporativo mayor (fusión, concurso, entrada en el mercado del cliente), publica también en senales.criticas

**Terminado cuando:** eventos_relevantes = publicados en el canal

**Guardarraíles:**
- Describe hechos, no intenciones.

## Notas relacionadas
- [[DW-01-vigia-web]]
- [[DW-02-vigia-corporativo]]
- [[DW-03-vigia-sector-publico]]
- [[DW-04-vigia-innovacion]]
- [[DW-05-vigia-talento]]
- [[DW-06-vigia-voz-cliente]]
- [[DW-07-vigia-medios]]
- [[DW-08-vigia-mercado]]
- [[DW-19-alertas-flash]]
- [[alerta-flash]]
- [[lectura-newsletters-competencia]]
- [[KB-MET-02-senales-y-relevancia]]
