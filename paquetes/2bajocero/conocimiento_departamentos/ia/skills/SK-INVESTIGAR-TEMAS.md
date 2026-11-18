---
id: SK-INVESTIGAR-TEMAS
tipo: skill
nombre: Investigar temas y tendencias
categoria: Ideación
version: 3.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-01]
mcp_requeridos: [MCP-INVESTIGACION]
mcp_opcionales: [MCP-YOUTUBE, MCP-ANALITICA, MCP-AFILIADOS, MCP-CONTENIDOS]
---

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Cognition Workers

## Descripción
Encuentra temas con demanda real para profesionales, mandos y responsables de operaciones de empresas de servicios en España con equipos de 10-50 personas, y consultores (no autónomos de 1-10: eso es Pymetódica), cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Cognition Workers.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece un lanzamiento probado o un caso de uso medido en un equipo.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: Reglamento de IA en EUR-Lex y Oficina de IA de la Comisión Europea, AESIA, guías de la AEPD (RGPD) y documentación oficial y precios de cada herramienta

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Cognition Workers.
2. Calendario: revisa los momentos del vertical (lanzamientos de modelos y herramientas (ventana de 48-72 h), fechas de aplicación del Reglamento de IA (siempre de EUR-Lex), planificación y presupuestos (septiembre y enero), eventos del sector); quédate con los que caen en la ventana de publicación (48-72 h para lanzamientos (solo tras probarlo); 4 semanas para fechas regulatorias). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «cómo usar ChatGPT en el trabajo», «agentes de IA para empresas», «automatizar correos con IA», «Copilot en Excel», «resumir reuniones con IA», «IA y protección de datos en la empresa»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.xataka.com/feedburner.xml,https://www.genbeta.com/feedburner.xml,https://openai.com/news/rss.xml,https://huggingface.co/blog/feed.xml", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para profesionales, mandos y responsables de operaciones de empresas de servicios en España con equipos de 10-50 personas, y consultores (no autónomos de 1-10: eso es Pymetódica).
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre casos de uso de IA en el trabajo, agentes, automatización, comparativas de herramientas y adopción en equipos, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: r/ChatGPT, r/LocalLLaMA y r/automation para detectar casos y fallos reales (inv_reddit); si no responde, inv_buscar_web «<herramienta> caso de uso empresa».
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal (demo real cronometrada (antes y después en minutos), flujo completo en 3 pasos, prompt o plantilla descargable, comparativa probada con fecha, «dónde falla» con límites honestos), 2 ganchos de apertura en el tono de la marca (modelo: «De 40 a 8 minutos: así preparo el informe semanal con IA», «Lo que <herramienta> no te cuenta», «Antes de meter datos de clientes en una IA, revisa esto»), señales con URL, intención de búsqueda, vía de ingreso (talleres B2B, implantación de agentes con CWP, consultoría, cursos y plantillas, afiliación a software de IA declarada, patrocinios), fecha de caducidad y si es sensible (empleo y despidos por IA, vigilancia de trabajadores, decisiones automatizadas sobre personas, menores, deepfakes).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en capacidad, precio o resultado no probado por nosotros con fecha; datos personales, confidenciales o de clientes en una herramienta sin base legal; prometer ahorro o sustitución de empleos; uso de alto riesgo del Reglamento de IA sin advertir obligaciones; herramienta recomendada por comisión sin declararla; sugerir relación con Cognition AI, Devin u otras marcas parecidas; clonar voces o imágenes de personas reales sin permiso.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (empleo y despidos por IA, vigilancia de trabajadores, decisiones automatizadas sobre personas, menores, deepfakes) siempre marcados como sensibles y consultados con HUM-02.
- Máximo 5 búsquedas de YouTube al día. Si una herramienta falla, sigue con las demás y dilo en la salida; no inventes la señal.
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-INVESTIGACION`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`
- `MCP-ANALITICA`
- `MCP-AFILIADOS`
- `MCP-CONTENIDOS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/ia/organizacion/marca|marca]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
