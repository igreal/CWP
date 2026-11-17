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

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Subacuático

## Descripción
Encuentra temas con demanda real para buceadores hispanohablantes, desde quien quiere bautizarse hasta quien viaja a bucear, cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Subacuático.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece la temporada de un destino o un lanzamiento de equipo.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: certificadoras (PADI, SSI, CMAS/FEDAS), DAN Europe para seguridad, parques y reservas marinas, WoRMS y GBIF (inv_especie)

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Subacuático.
2. Calendario: revisa los momentos del vertical (temporadas de cada destino y de avistamientos de KB-TEMPORADAS, verano y puentes, Black Friday y Navidad para equipo, ferias y lanzamientos de equipo); quédate con los que caen en la ventana de publicación (6-10 semanas antes de la temporada (KB-TEMPORADAS)). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «mejor ordenador de buceo», «dónde bucear en <mes>», «curso open water precio», «buceo en Mar Rojo», «máscara de buceo graduada», «crucero de buceo»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.deeperblue.com/feed/,https://www.scubadivingmag.com/feed/", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para buceadores hispanohablantes, desde quien quiere bautizarse hasta quien viaja a bucear.
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre equipo, destinos, cruceros, técnica y vida marina, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: r/scuba, r/scubadiving y r/underwaterphotography (inv_reddit); si no responde, inv_buscar_web «<tema> foro buceo». Vida marina: inv_especie para el nombre científico aceptado antes de proponer una ficha de especie.
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal (comparativa de equipo, guía de destino por meses, ficha de especie, short de técnica, vídeo largo de crucero), 2 ganchos de apertura en el tono de la marca (modelo: «El fallo de flotabilidad que más aire consume», «<Destino>: el mes exacto para ver <especie>», «<Equipo A> o <Equipo B>: veredicto»), señales con URL, intención de búsqueda, vía de ingreso (afiliación a tiendas de equipo, a viajes y cruceros de buceo y a actividades; compromisos con marcas), fecha de caducidad y si es sensible (accidentes, descompresión, apnea profunda, salud del buceador; DW-11 revisa siempre).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en técnica o seguridad que contradiga a las certificadoras o a DAN; animar a superar el nivel de certificación o los límites de profundidad; interacción con fauna protegida o prácticas no sostenibles; precio o disponibilidad sin fuente y fecha.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (accidentes, descompresión, apnea profunda, salud del buceador; DW-11 revisa siempre) siempre marcados como sensibles y consultados con HUM-02.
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
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
