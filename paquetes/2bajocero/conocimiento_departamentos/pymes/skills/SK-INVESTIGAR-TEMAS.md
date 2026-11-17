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

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Pymetódica

## Descripción
Encuentra temas con demanda real para autónomos y micropymes de 1-10 personas que llevan su propia administración, cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Pymetódica.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece un plazo o cambio normativo publicado en BOE/AEAT.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: sede de la AEAT (calendario del contribuyente), Seguridad Social (RETA), BOE y portal de la factura electrónica

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Pymetódica.
2. Calendario: revisa los momentos del vertical (plazos trimestrales de IVA e IRPF y campaña de la Renta (fechas exactas siempre del calendario de la AEAT), cierre del ejercicio en diciembre, vuelta de agosto (septiembre), cambios normativos con fecha de entrada en vigor publicados en el BOE); quédate con los que caen en la ventana de publicación (6 semanas antes del plazo; recordatorio práctico 7-10 días antes). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «factura electrónica autónomos», «programa de facturación», «cuota de autónomos», «cómo reclamar una factura impagada», «control de gastos autónomo excel», «modelo 303»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.infoautonomos.com/feed/,https://www.pymesyautonomos.com/feedburner.xml,https://www.boe.es/rss/boe.php?s=1", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para autónomos y micropymes de 1-10 personas que llevan su propia administración.
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre rutinas de administración, facturación, cobros, herramientas de gestión y Excel para autónomos, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: solo si KB-REFERENTES lista subreddits en español de autónomos o pymes; si no, sustitúyelo por inv_buscar_web «<tema> foro autónomos».
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal (rutina de 15 minutos paso a paso, plantilla descargable, checklist de plazo, comparativa de software con pros y contras, caso con números de un negocio ficticio), 2 ganchos de apertura en el tono de la marca (modelo: «El error de facturación que te cuesta dinero cada trimestre», «Tu semana administrativa en 15 minutos», «Lo que cambia el <fecha> y qué tienes que hacer»), señales con URL, intención de búsqueda, vía de ingreso (plantillas y cursos propios, implantación de herramientas (B2B), afiliación a software de gestión), fecha de caducidad y si es sensible (inspecciones, sanciones, deudas con Hacienda o la Seguridad Social, despidos).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en normativa, plazo o importe sin enlace oficial y fecha; respuesta a un caso fiscal, laboral o legal concreto (se reformula a guía general + «consúltalo con tu gestoría»); promesa de ahorro, ayuda o subvención garantizada; software recomendado sin contras ni alternativas.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (inspecciones, sanciones, deudas con Hacienda o la Seguridad Social, despidos) siempre marcados como sensibles y consultados con HUM-02.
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
- [[paquetes/2bajocero/conocimiento_departamentos/pymes/skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/conocimiento_departamentos/pymes/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/pymes/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
