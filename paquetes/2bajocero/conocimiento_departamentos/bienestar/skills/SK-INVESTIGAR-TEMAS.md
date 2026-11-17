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

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Pausa Útil

## Descripción
Encuentra temas con demanda real para adultos de 25-50 años en España con estrés cotidiano, trabajo intenso o tareas de cuidado, cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Pausa Útil.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece un estudio o guía oficial reciente, o un momento del calendario.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: Ministerio de Sanidad (Estrategia de Salud Mental), OMS, Consejo General de la Psicología (Infocop), sociedades científicas y revisiones sistemáticas (Cochrane, PubMed) leídas con inv_leer_web

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Pausa Útil.
2. Calendario: revisa los momentos del vertical (vuelta de vacaciones (septiembre), cambios de hora (marzo y octubre), Navidad y cuesta de enero, épocas de exámenes, Día Mundial de la Salud Mental (10 de octubre), olas de calor y sueño. «Blue Monday» no es un hecho: solo para desmentirlo); quédate con los que caen en la ventana de publicación (4 semanas antes del momento; las prácticas guiadas son perennes). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «cómo dormir mejor», «técnicas de respiración para calmarse», «pausas activas en el trabajo», «cómo concentrarse», «estrés laboral qué hacer», «rutina para desconectar»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.infocop.es/feed/,https://www.psicologiaymente.com/feed,https://www.consalud.es/rss", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para adultos de 25-50 años en España con estrés cotidiano, trabajo intenso o tareas de cuidado.
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre respiración guiada, sueño, pausas breves, foco y hábitos basados en evidencia, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: solo para entender dudas y lenguaje reales (nunca citar usuarios ni casos personales); si no responde, inv_buscar_web «<tema> evidencia».
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal (pausa guiada de 60-90 s, «haz esto ahora» en 3 pasos, mito frente a evidencia con estudio citado, rutina de noche o de mañana, audio para Telegram), 2 ganchos de apertura en el tono de la marca (modelo: «Prueba esto antes de tu próxima reunión», «Lo que dice la evidencia sobre…», «60 segundos para bajar pulsaciones»), señales con URL, intención de búsqueda, vía de ingreso (productos digitales propios (programas, audios), afiliación a libros y apps con evidencia, bienestar laboral B2B), fecha de caducidad y si es sensible (duelo, trauma, adicciones, menores, embarazo, trastornos diagnosticados).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en diagnóstico, tratamiento, medicación o «cura»; sustituir terapia; técnica sin evidencia presentada como eficaz; testimonio inventado; suicidio, autolesión o TCA sin protocolo (024 y 112) y sin aprobación expresa de HUM-02.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (duelo, trauma, adicciones, menores, embarazo, trastornos diagnosticados) siempre marcados como sensibles y consultados con HUM-02.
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
- [[paquetes/2bajocero/conocimiento_departamentos/bienestar/skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/conocimiento_departamentos/bienestar/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/bienestar/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
