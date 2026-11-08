---
id: SK-VIGILAR-TENDENCIAS
tipo: skill
nombre: Vigilar cuentas referentes y tendencias
categoria: Ideación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-12]
mcp_requeridos: [MCP-INVESTIGACION, MCP-SHEETS]
mcp_opcionales: [MCP-YOUTUBE]
---

# SK-VIGILAR-TENDENCIAS · Vigilar cuentas referentes y tendencias

## Descripción
Revisa las cuentas referentes del departamento y anota en el Radar señales con fuente e ideas propias derivadas.

## Cuándo usarla
Cada lunes, y bajo petición de DW-01 o HUM-02.

## Entradas
- KB-REFERENTES
- KB-SEO-PILARES

## Procedimiento
1. yt_buscar de los pilares y yt_canal + yt_videos de los canales referentes (últimas 4 semanas).
2. inv_competencia_rss, inv_autocompletar, inv_reddit; inv_leer_web para confirmar una señal.
3. Instagram y TikTok: solo las notas de KB-REFERENTES revisadas por una persona.
4. sheets_anexar_fila en Radar por señal (máximo 10): Fecha, Tema, Señal "tendencia", Fuente, URL, Patrón, Idea propia, Sensible, Decisión vacía.
5. enviar_mensaje a DW-01 «Radar semanal · <fecha>» con las 3 mejores ideas.

## done_when
Hay entre 1 y 10 filas nuevas en Radar con Señal "tendencia" y URL, y se ha enviado el mensaje «Radar semanal» a DW-01.

## Errores frecuentes
- Idea con el mismo título o gancho literal que la fuente: reescríbela como idea propia o descártala.
- Señal sin URL: no se anota.
