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

# SK-VIGILAR-TENDENCIAS · Vigilar cuentas referentes y tendencias · Cognition Workers

## Descripción
Cada semana detecta qué temas, formatos y ganchos destacan en cuentas parecidas a Cognition Workers y lo convierte en ideas propias y originales para su público (profesionales, mandos y responsables de operaciones de empresas de servicios en España con equipos de 10-50 personas, y consultores (no autónomos de 1-10: eso es Pymetódica)).

## Cuándo usarla
Cada lunes, y bajo petición de DW-01 o HUM-02.

## Entradas
- KB-REFERENTES y KB-PILARES del departamento
- Radar de la semana anterior (registro_listar(tipo="radar"))

## Procedimiento
1. inv_fecha y lectura de KB-REFERENTES y KB-PILARES. Si KB-REFERENTES está vacío, propone a HUM-02 (notificar_usuario tipo "duda") 5-10 referentes por plataforma entre divulgadores de IA aplicada al trabajo, consultoras que publican casos y canales de producto de las herramientas, y sigue solo con YouTube y web.
2. YouTube: yt_canal y yt_videos de cada canal referente (últimas 4 semanas) y yt_buscar de 3-5 temas de los pilares (casos de uso de IA en el trabajo, agentes, automatización, comparativas de herramientas y adopción en equipos). Marca como atípico el vídeo que dobla la mediana de visualizaciones de su canal.
3. Medios: inv_competencia_rss(fuentes_rss="https://www.xataka.com/feedburner.xml,https://www.genbeta.com/feedburner.xml,https://openai.com/news/rss.xml,https://huggingface.co/blog/feed.xml", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para profesionales, mandos y responsables de operaciones de empresas de servicios en España con equipos de 10-50 personas, y consultores (no autónomos de 1-10: eso es Pymetódica).
4. Demanda emergente: inv_autocompletar de los temas atípicos y compárala con el Radar de la semana anterior; lo que aparece nuevo es tendencia.
5. Conversación: r/ChatGPT, r/LocalLLaMA y r/automation para detectar casos y fallos reales (inv_reddit); si no responde, inv_buscar_web «<herramienta> caso de uso empresa».
6. Instagram y TikTok: solo las notas de KB-REFERENTES revisadas por una persona; no navegues ni extraigas datos de esas plataformas.
7. Para cada atípico, extrae el patrón: tema, formato, duración, gancho de los 3 primeros segundos, estructura y cadencia de la serie.
8. Convierte el patrón en idea propia de Cognition Workers: otro título, otro ejemplo y nuestro ángulo (modelo de gancho: «De 40 a 8 minutos: así preparo el informe semanal con IA», «Lo que <herramienta> no te cuenta», «Antes de meter datos de clientes en una IA, revisa esto»). Prueba de originalidad: si al quitar el nombre de la fuente la idea sigue pareciendo suya, reescríbela o descártala.
9. backlog_listar(texto=<tema>): si ya hay una pieza con esa idea, anótalo en lugar de repetirla.
10. registro_guardar(tipo="radar", clave=<URL>, fecha=<hoy>) por señal (máximo 10), con datos_json: tema, senal "tendencia", fuente (cuenta o canal), url, patron, idea_propia y sensible (sí si toca empleo y despidos por IA, vigilancia de trabajadores, decisiones automatizadas sobre personas, menores, deepfakes); sin estado hasta que DW-01 decida.
11. enviar_mensaje a DW-01 «Radar semanal · <fecha>» con las 3 mejores ideas y su porqué frente a KB-MARCA; propone a HUM-02 altas y bajas de referentes si las ves.

## Salidas
- Entre 1 y 10 señales nuevas en el radar con URL y patrón
- Mensaje «Radar semanal» a DW-01

## done_when
Hay entre 1 y 10 filas nuevas en Radar con Señal "tendencia" y URL, y se ha enviado el mensaje «Radar semanal» a DW-01.

## Validaciones y guardarraíles
- Se capta el patrón, nunca el contenido: ninguna idea reproduce el título, el guion, la imagen, la música ni la frase de otra cuenta.
- Ideas que caen en capacidad, precio o resultado no probado por nosotros con fecha; datos personales, confidenciales o de clientes en una herramienta sin base legal; prometer ahorro o sustitución de empleos; uso de alto riesgo del Reglamento de IA sin advertir obligaciones; herramienta recomendada por comisión sin declararla; sugerir relación con Cognition AI, Devin u otras marcas parecidas; clonar voces o imágenes de personas reales sin permiso: no se proponen.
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
- [[paquetes/2bajocero/conocimiento_departamentos/ia/organizacion/01-empresa|01-empresa]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[DW-12-vigia-tendencias]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
