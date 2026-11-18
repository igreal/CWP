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

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Empleo Público Claro

## Descripción
Encuentra temas con demanda real para personas de 18-45 años en España que se plantean opositar o ya preparan oposiciones (AGE, comunidades, entidades locales, FCSE, sanidad y educación), cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Empleo Público Claro.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece una convocatoria publicada en el boletín oficial.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: BOE sección II.B (oposiciones y concursos), boletines autonómicos y provinciales, punto de acceso de empleo público de administracion.gob.es, webs de los organismos convocantes

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Empleo Público Claro.
2. Calendario: revisa los momentos del vertical (aprobación de la oferta de empleo público y publicación de cada convocatoria, plazos de instancias, listas de admitidos, fechas de examen y notas, septiembre (inicio de la preparación) y enero (propósitos). Toda fecha sale del boletín oficial, nunca de una academia); quédate con los que caen en la ventana de publicación (el mismo día de la publicación oficial para convocatorias (48 h máximo); 4 semanas antes para orientación de temporada). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «oposiciones sin carrera», «oposiciones con más plazas», «oposiciones auxiliar administrativo», «requisitos policía nacional», «cuánto cobra un funcionario», «cómo empezar a opositar»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.boe.es/rss/boe.php?s=2B,https://www.20minutos.es/rss/empleo/", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para personas de 18-45 años en España que se plantean opositar o ya preparan oposiciones (AGE, comunidades, entidades locales, FCSE, sanidad y educación).
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre cómo empezar a opositar, técnica de estudio, tests y esquemas, día a día de un opositor, explicaciones de convocatorias, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: solo si KB-REFERENTES lista subreddits de opositores; si no, inv_buscar_web «<oposición> foro opositores» para captar dudas.
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal («convocatoria en 60 s» con enlace al boletín, test diario de 5 preguntas, esquema de tema, comparativa de cuerpos por requisitos y sueldo, planificador de estudio), 2 ganchos de apertura en el tono de la marca (modelo: «Ya es oficial: <plazas> plazas de <cuerpo> y el plazo acaba el <fecha>», «5 preguntas de <tema> que caen siempre», «Oposiciones sin carrera: requisitos reales»), señales con URL, intención de búsqueda, vía de ingreso (tests, esquemas y planificadores propios, afiliación a academias y libros declarada, leads B2B para academias), fecha de caducidad y si es sensible (impugnaciones, tribunales, polémicas de procesos, cupo de discapacidad, bajas y conciliación).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en número de plazas, fecha, requisito o temario sin enlace a la convocatoria oficial; previsión o rumor presentado como oficial; prometer aprobar o plaza segura; asesoramiento jurídico de un caso concreto (recursos, impugnaciones); academia recomendada por comisión sin declararla.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (impugnaciones, tribunales, polémicas de procesos, cupo de discapacidad, bajas y conciliación) siempre marcados como sensibles y consultados con HUM-02.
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
- [[paquetes/2bajocero/conocimiento_departamentos/empleo/organizacion/marca|marca]]
- [[paquetes/2bajocero/conocimiento_departamentos/empleo/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/empleo/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
