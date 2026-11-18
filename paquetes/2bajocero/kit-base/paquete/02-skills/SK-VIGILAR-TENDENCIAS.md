---
id: SK-VIGILAR-TENDENCIAS
tipo: skill
nombre: Vigilar cuentas referentes y tendencias
categoria: Ideación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-12]
mcp_requeridos: [MCP-INVESTIGACION, MCP-CONTENIDOS]
mcp_opcionales: [MCP-YOUTUBE]
---

# SK-VIGILAR-TENDENCIAS · Vigilar cuentas referentes y tendencias · la marca de tu departamento (KB-MARCA)

> Versión genérica del kit. Cada departamento la sustituye por la suya en `conocimiento_departamentos/<vertical>/skills/`; si la estás usando, tu departamento aún no tiene la propia: trabaja solo con su KB-MARCA, KB-PILARES y KB-REFERENTES y avisa a HUM-02.

## Descripción
Cada semana detecta qué temas, formatos y ganchos destacan en cuentas parecidas a la marca de tu departamento (KB-MARCA) y lo convierte en ideas propias y originales para su público (el público de KB-MARCA).

## Cuándo usarla
Cada lunes, y bajo petición de DW-01 o HUM-02.

## Entradas
- KB-REFERENTES y KB-PILARES del departamento
- Radar de la semana anterior (registro_listar(tipo="radar"))

## Procedimiento
1. inv_fecha y lectura de KB-REFERENTES y KB-PILARES. Si KB-REFERENTES está vacío, propone a HUM-02 (notificar_usuario tipo "duda") 5-10 referentes por plataforma entre las cuentas de KB-REFERENTES, y sigue solo con YouTube y web.
2. YouTube: yt_canal y yt_videos de cada canal referente (últimas 4 semanas) y yt_buscar de 3-5 temas de los pilares (los pilares de KB-PILARES). Marca como atípico el vídeo que dobla la mediana de visualizaciones de su canal.
3. Medios: inv_competencia_rss con fuentes_rss = los feeds de KB-REFERENTES (si no hay, sin parámetro): qué publican esta semana los medios del vertical.
4. Demanda emergente: inv_autocompletar de los temas atípicos y compárala con el Radar de la semana anterior; lo que aparece nuevo es tendencia.
5. Conversación: solo los subreddits que liste KB-REFERENTES.
6. Instagram y TikTok: solo las notas de KB-REFERENTES revisadas por una persona; no navegues ni extraigas datos de esas plataformas.
7. Para cada atípico, extrae el patrón: tema, formato, duración, gancho de los 3 primeros segundos, estructura y cadencia de la serie.
8. Convierte el patrón en idea propia de la marca de tu departamento (KB-MARCA): otro título, otro ejemplo y nuestro ángulo (modelo de gancho: los que funcionen en KB-REFERENTES). Prueba de originalidad: si al quitar el nombre de la fuente la idea sigue pareciendo suya, reescríbela o descártala.
9. backlog_listar(texto=<tema>): si ya hay una pieza con esa idea, anótalo en lugar de repetirla.
10. registro_guardar(tipo="radar", clave=<URL>, fecha=<hoy>) por señal (máximo 10), con datos_json: tema, senal "tendencia", fuente (cuenta o canal), url, patron, idea_propia y sensible (sí si toca los que marque KB-SEGURIDAD-ETICA); sin estado hasta que DW-01 decida.
11. enviar_mensaje a DW-01 «Radar semanal · <fecha>» con las 3 mejores ideas y su porqué frente a KB-MARCA; propone a HUM-02 altas y bajas de referentes si las ves.

## Salidas
- Entre 1 y 10 señales nuevas en el radar con URL y patrón
- Mensaje «Radar semanal» a DW-01

## done_when
Hay entre 1 y 10 filas nuevas en Radar con Señal "tendencia" y URL, y se ha enviado el mensaje «Radar semanal» a DW-01.

## Validaciones y guardarraíles
- Se capta el patrón, nunca el contenido: ninguna idea reproduce el título, el guion, la imagen, la música ni la frase de otra cuenta.
- Ideas que caen en las líneas rojas de KB-ORG-04 y KB-SEGURIDAD-ETICA: no se proponen.
- Solo fuentes públicas y APIs oficiales; nada de datos personales de seguidores ni comentaristas.
- Señal sin URL: no se anota. Si una herramienta falla, sigue con las demás y dilo en el mensaje.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-INVESTIGACION`
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[DW-12-vigia-tendencias]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
