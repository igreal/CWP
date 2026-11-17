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

# SK-INVESTIGAR-TEMAS · Investigar temas y tendencias · Gasto Bajo Cero

## Descripción
Encuentra temas con demanda real para adultos de 25-55 años en España que gestionan las facturas y la compra de su hogar, cruzando señales independientes (búsqueda, competencia, conversación, calendario oficial y datos propios), y los convierte en fichas de idea con un ángulo propio de Gasto Bajo Cero.

## Cuándo usarla
A diario antes de rellenar el backlog (ronda corta); los lunes en profundidad, junto con el Radar de DW-12; y en el momento en que aparece un cambio de precio o de regulación publicado por CNMC, BOE o un organismo oficial.

## Entradas
- KB-MARCA, KB-PILARES, KB-TEMPORADAS, KB-REFERENTES y KB-SEGURIDAD-ETICA del departamento
- Conclusiones y radar del departamento (registro_listar(tipo="conclusion"), registro_listar(tipo="radar"))
- Fuentes oficiales del vertical: CNMC (comparador de ofertas de energía), OMIE y Red Eléctrica (precios), IDAE (eficiencia), INE (IPC), Ministerio para la Transición Ecológica (bono social), organismos de consumo

## Procedimiento
1. inv_fecha y lectura de KB-MARCA y KB-PILARES: fija la fecha real y trabaja solo con la promesa, el público y los pilares de Gasto Bajo Cero.
2. Calendario: revisa los momentos del vertical (olas de frío y de calor (calefacción y aire), revisiones de precio de telefonía y seguros a principio de año, cuesta de enero, vuelta al cole, rebajas, Black Friday, cambios regulados de tarifas o ayudas publicados en el BOE); quédate con los que caen en la ventana de publicación (2-4 semanas antes del pico de consumo o de la renovación). Confirma cada fecha con inv_leer_web en la fuente oficial antes de usarla.
3. Datos propios: gsc_oportunidades y gsc_consultas (lo que casi posicionamos), los registros «conclusion» de DW-07 y af_oportunidades (productos o programas con demanda sin pieza).
4. Demanda: inv_autocompletar de 3-5 consultas del vertical (punto de partida: «cómo bajar la factura de la luz», «PVPC o mercado libre», «bono social eléctrico requisitos», «ahorrar en la compra del supermercado», «seguro de hogar más barato», «cambiar de compañía de fibra»). Las preguntas que aparecen con «cómo», «cuál», «mejor» o «precio» son ideas candidatas.
5. Competencia: inv_competencia_rss(fuentes_rss="https://www.cnmc.es/rss.xml,https://www.idae.es/rss.xml,https://www.ocu.org/rss,https://www.ahorradoras.com/feed/", max_por_fuente=10): qué publican esta semana los medios del vertical. Anota temas repetidos en 2 o más medios y temas que nadie explica bien para adultos de 25-55 años en España que gestionan las facturas y la compra de su hogar.
6. Vídeo: yt_buscar (máximo 2 al día; 5 los lunes) sobre facturas explicadas, ahorro en luz, gas, agua, telefonía, seguros y compra, últimos 90 días. Registra formato, duración y gancho de los que destacan; nunca su guion.
7. Conversación: solo si KB-REFERENTES lista subreddits de ahorro o consumo en España; si no, inv_buscar_web «<tema> opiniones foro».
8. Regla de 2 señales: una idea solo es candidata si la respaldan al menos 2 señales de tipos distintos (por ejemplo, autocompletar y competencia, o calendario oficial y Search Console). Con una sola señal va al Radar como «Vigilar».
9. Ficha de idea por candidata: tema, pregunta exacta que responde, público concreto, pilar, ángulo propio (qué haremos mejor que lo que ya existe), formato principal (revisión de 10 minutos con la factura delante, factura explicada con números ficticios, plantilla o calculadora, comparativa con metodología y comisión declarada, «antes y después» con supuestos explícitos), 2 ganchos de apertura en el tono de la marca (modelo: «Revisa esta línea de tu factura: puede que pagues de más», «10 minutos para bajar tu factura de <servicio>», «El error que encarece tu seguro de hogar»), señales con URL, intención de búsqueda, vía de ingreso (afiliación a comparadores y comercializadoras (comisión declarada en la pieza), productos de hogar, plantillas de presupuesto, patrocinios y B2B), fecha de caducidad y si es sensible (pobreza energética, cortes de suministro, deudas, hogares vulnerables (siempre con recursos oficiales)).
10. Pasa cada ficha a SK-PUNTUAR-IDEA. Anota en el radar las señales útiles que no llegan a idea (registro_guardar(tipo="radar", estado="Vigilar")).

## Salidas
- Entre 5 y 12 fichas de idea al día (hasta 20 los lunes), cada una con al menos 2 señales y sus URL
- Señales nuevas en el radar (registro_guardar(tipo="radar")) para las señales sueltas

## done_when
Hay al menos 5 fichas de idea completas entregadas a SK-PUNTUAR-IDEA, cada una con 2 o más señales de tipos distintos y URL verificable, o se ha avisado a HUM-02 con notificar_usuario de qué fuente falló.

## Validaciones y guardarraíles
- Inspirarse no es copiar: ninguna ficha reproduce el título, el guion, la imagen ni la frase de otra cuenta; el ángulo propio es obligatorio.
- Filtro previo, antes de dedicar tiempo a una idea: se descarta si cae en inversión, criptoactivos, acciones o fondos; préstamos, tarjetas o hipotecas concretas; ahorro garantizado; ayuda, bono social o tarifa regulada sin fuente oficial; ranking de compañías sin metodología ni comisión declarada; facturas o datos personales reales sin permiso.
- Fechas, cifras, precios y requisitos solo de fuente oficial o primaria, con enlace y fecha de consulta; lo que no se pueda confirmar se marca «⚠ verificar» y no pasa a Pendiente.
- Temas sensibles (pobreza energética, cortes de suministro, deudas, hogares vulnerables (siempre con recursos oficiales)) siempre marcados como sensibles y consultados con HUM-02.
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
- [[paquetes/2bajocero/conocimiento_departamentos/ahorro/organizacion/marca|marca]]
- [[paquetes/2bajocero/conocimiento_departamentos/ahorro/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/ahorro/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
