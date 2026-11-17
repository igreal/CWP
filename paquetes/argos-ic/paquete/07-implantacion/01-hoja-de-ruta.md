# Hoja de ruta de implantación (Argos en CWP 5)

| Semana | Qué | Quién | Puerta |
|---|---|---|---|
| 0 | Instalar conectores, cargar el `.cwpkg`, configurar `vigilancia.yaml`, `listas.yaml` y `difusion.yaml` (transporte `archivo`) | HUM-04, HUM-05 | Tests de conectores en verde |
| 1 | Activar U-REC y U-GRA (DW-01…10) y las tareas T-01…T-10: línea base de todas las fuentes | HUM-04 | Barridos sin errores 3 días seguidos |
| 2 | Activar U-ANA (DW-11…15). Primer boletín en `archivo`, revisado entero por HUM-01 y HUM-02 | HUM-01 | Boletín aceptado con < 30 % de cambios |
| 3 | Activar U-CUM y U-ENT (DW-18…23). Cambiar a `smtp`/`gmail`/`m365`. Primer envío real a la lista de dirección con aprobación | HUM-01 | Envío sin errores ni quejas |
| 4–6 | Lista comercial, alertas flash, [[battlecards]] (DW-19, DW-20, DW-21) | HUM-05 | Alertas innecesarias < 20 % |
| 6–12 | Simulación (DW-16, DW-17), deep dive trimestral y track record público | HUM-03 | Primeras predicciones resueltas |

## Autonomía

Se sube de nivel por datos, nunca por calendario: aceptación sostenida de los entregables de cada agente (≥ 90 % en 50 entregas) y aprobación de su responsable. El envío de email (`boletin_enviar`) **siempre** requiere aprobación de HUM-01, sea cual sea el nivel del agente.

## Coste de IA orientativo

Los barridos son deterministas y no consumen tokens. El LLM interpreta señales, analiza y redacta: con Gemini Flash-Lite o Qwen Flash, del orden de 1–3 M de tokens por cliente y semana (pocos euros), según el número de competidores.

## Notas relacionadas
- [[00-analisis-empresa]]
- [[KB-ORG-01-organigrama]]
- [[KB-ORG-03-mapa-agentes]]
- [[KB-OPS-01-configuracion-cliente]]
