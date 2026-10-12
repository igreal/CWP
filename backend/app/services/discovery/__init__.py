"""CWP Spider · Descubrimiento y Transformación.

Piezas (todas en el contexto de empresa):

- ``sources/``     lectores de cada sistema (Graph, Jira, ficheros, Gmail, demo) → elementos normalizados
- ``ingest``       normalización, seudonimización, claves de correlación, enlaces y ruido
- ``classify``     entregable · coordinación · producción · estado · ruido (reglas → modelo → LLM)
- ``mining``       casos, actividades, variantes, conformidad y métricas por paso
- ``findings``     hallazgos (cuellos, trabajo en la sombra, registro tardío, desvíos…)
- ``opportunities`` oportunidades puntuadas a partir de los hallazgos
- ``proposals``    contrato de propuesta, puertas humanas y borradores de agente
- ``evaluation``   replay histórico, métricas de sombra e impacto
- ``tools``        herramientas internas de los digital workers de Transformación
- ``pipeline``     orquestación de una campaña y barrido del ticker
"""
