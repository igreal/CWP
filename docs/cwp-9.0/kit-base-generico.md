# Especificación: kit-base genérico de 2bajocero (texto autorizado por el lead)

Aplica SOLO estas sustituciones y estos textos. Cualquier línea específica de Subacuático/buceo que no
encaje en una regla: NO la reescribas; déjala igual y añádela al informe (archivo:línea + texto).

## A. Párrafo de contexto (12 agentes, idéntico)
Sustituir la línea que empieza por «Trabajas en Subacuático, medio digital de buceo en español …» por:

Trabajas en la marca de tu departamento, uno de los medios de 2bajocero, agencia de [[contenidos]] con IA. Su nombre, promesa, público, tono, canales, cuentas y modelo de ingresos están en KB-MARCA y KB-ORG-01 de tu departamento: léelos antes de decidir nada y no mezcles nunca marcas, cuentas ni datos de otro departamento. Eres un Digital Worker de una empresa híbrida: personas que deciden y aprueban, agentes que ejecutan.

## B. Sustituciones literales (en 00-organizacion, 01-agentes, 02-skills, 05-procedimientos, 06-plantillas del kit)
| Texto actual | Texto nuevo |
|---|---|
| `de Subacuático.` en las líneas «Eres DW-xx, …» | `de la marca de tu departamento.` |
| `www.subacuatico.com` | `la web del departamento (KB-ORG-01 → Canales)` |
| `@subacuatico_web` | `la cuenta de Instagram del departamento (cuenta_listar de MCP-CONTENIDOS)` |
| `BacklogSubacuatico` | `el backlog del departamento` |
| `que los buceadores quieren leer` | `que el público de la marca quiere leer (KB-MARCA → Público)` |
| `Escribes como un instructor de buceo con experiencia que explica a un compañero: cercano, apasionado y riguroso` | `Escribes con la voz definida en KB-GUIA-ESTILO de tu departamento` |
| `verificador de hechos y de seguridad del buceo` | `verificador de hechos, seguridad y cumplimiento` |
| `La seguridad del buceo, la honestidad comercial` | `La seguridad y el cumplimiento propios del vertical (KB-SEGURIDAD-ETICA), la honestidad comercial` |
En el front matter de DW-11 y de SK-VERIFICAR-SEGURIDAD-BUCEO cambia solo `nombre:` a «Verificador de hechos, seguridad y cumplimiento» / «Verificar hechos, seguridad y cumplimiento». No cambies ids ni nombres de fichero (otras referencias dependen de ellos).

## C. Conocimiento: lo que es del vertical va al overlay
Ficheros del kit que son de buceo: `00-organizacion/01-empresa.md` y, en 04-conocimiento, `04-guia-estilo.md`, `05-guia-visual.md`, `06-seguridad-etica-buceo.md`, `08-afiliacion-programas.md`, `10-canales.md`, `11-seo-y-pilares.md`, `12-temporadas.md`.
1. Copia cada uno, sin cambios, al overlay de `buceo` en la misma ruta relativa dentro de su área (para que sustituya al del kit).
2. En el kit, sustitúyelo por un stub que conserve el front matter (mismo `id`, `tipo`, `nombre` genérico sin «buceo») y este cuerpo:
   `# <nombre>` + línea en blanco + «Este documento lo define cada departamento en su conocimiento propio. Si lees este texto, tu departamento aún no lo tiene: no inventes su contenido; avisa con notificar_usuario(tipo="duda") a la persona responsable.»
3. Para `pymes` y `bienestar`, crea en su overlay `01-empresa.md` (mismo front matter que el de buceo, nombre de la marca) y `06-seguridad-etica-buceo.md` (mismo id KB-SEGURIDAD-ETICA, nombre «Seguridad, ética y cumplimiento») con el contenido de la sección D. Los demás ficheros del vertical se quedan con el stub.
4. Sustituye los `marca.md` de pymes y bienestar por la sección D (Nombre/Promesa/Público/Tono/Temas prohibidos/Cumplimiento/Ingresos).

## D. Contenido de marca autorizado

### Pymetódica (pymes)
- Nombre: Pymetódica
- Promesa: poner en orden la gestión de un autónomo o una micropyme con rutinas de 15 minutos: facturas, cobros, tareas, herramientas y datos, sin jerga.
- Público: autónomos y micropymes en España (1-10 personas) que llevan ellos mismos la administración; gestorías pequeñas como prescriptoras.
- Tono: español de España, práctico y directo, tuteo; como un compañero ordenado que ya pasó por ahí; ejemplos con números y plantillas.
- Temas prohibidos:
  - Asesoramiento fiscal, laboral o legal personalizado: ante un caso concreto, «consúltalo con tu gestoría o asesoría».
  - Prometer ahorros, ayudas o subvenciones garantizadas.
  - Afirmar plazos, obligaciones o normativa sin fuente oficial enlazada y fechada (AEAT, BOE, Seguridad Social).
  - Recomendar software por su comisión ocultando alternativas o sus contras.
  - Usar datos de clientes o empresas reales sin permiso.
- Cumplimiento: normativa citada con enlace oficial y fecha de consulta; afiliación, patrocinio e IA siempre declarados (KB-NORMATIVA-PUBLICIDAD); toda pieza pública tiene un aprobador humano identificado.
- Ingresos: B2B (plantillas, cursos cortos, implantación de herramientas), productos digitales y afiliación a software de gestión.

### Pausa Útil (bienestar)
- Nombre: Pausa Útil
- Promesa: pausas y hábitos breves, basados en evidencia, para gestionar el estrés, el sueño y el foco en el día a día, sin diagnóstico ni terapia.
- Público: adultos de 25 a 50 años en España con estrés cotidiano, trabajo intenso o cuidado de otras personas.
- Tono: cálido, sereno y concreto; tuteo; frases cortas; sin promesas milagro ni culpa.
- Temas prohibidos:
  - Diagnosticar o insinuar que alguien tiene un trastorno.
  - Sustituir o desaconsejar terapia o medicación; recomendar fármacos o suplementos.
  - Tratar autolesión o suicidio fuera del protocolo de crisis.
  - Presentar como eficaces métodos sin evidencia; dar cifras clínicas sin fuente.
  - Inventar testimonios o casos.
- Cumplimiento: aviso fijo «Contenido divulgativo; no sustituye la atención de un profesional de la salud.»; ante señales de crisis en contenido o comentarios: indicar el 024 (línea de atención a la conducta suicida) y el 112, y escalar de inmediato a una persona; fuentes: organismos sanitarios y revisiones científicas; afiliación, patrocinio e IA siempre declarados; aprobador humano identificado en cada pieza.
- Ingresos: productos digitales (guías, programas de 21 días), afiliación a libros y apps, patrocinios y bienestar laboral B2B.

## E. Contenido de marca autorizado — verticales V4–V6

### V4 · empleo · Empleo Público Claro
- Nombre: Empleo Público Claro
- Promesa: explicar el empleo público en España con claridad: qué plazas salen, qué piden y cómo prepararse paso a paso, con test y esquemas diarios.
- Público: personas de 18-45 años en España que se plantean opositar o ya preparan oposiciones (AGE, comunidades autónomas, entidades locales, Fuerzas y Cuerpos de Seguridad, sanidad y educación) y buscan un empleo estable.
- Tono: español de España, claro y motivador sin humo, tuteo; datos siempre con fuente y fecha; empatía con el esfuerzo del opositor.
- Temas prohibidos:
  - Prometer aprobar, «plaza asegurada» o resultados garantizados.
  - Dar fechas, número de plazas, requisitos o temarios sin enlace a la convocatoria oficial (BOE, boletín autonómico o provincial, web del organismo).
  - Presentar como oficial una previsión, estimación o rumor.
  - Asesoramiento jurídico personalizado sobre recursos, impugnaciones o casos concretos: «consúltalo con el órgano convocante o con un profesional».
  - Recomendar academias o plataformas por su comisión ocultando alternativas o sus contras.
  - Ridiculizar a opositores, cuerpos o administraciones.
- Cumplimiento: toda convocatoria, plazo o cifra de plazas con enlace oficial y fecha de consulta; lo no publicado se etiqueta como «previsión» con su fuente; afiliación, patrocinio e IA siempre declarados (KB-NORMATIVA-PUBLICIDAD); toda pieza pública tiene un aprobador humano identificado.
- Ingresos: afiliación a academias y plataformas de test, captación de contactos para academias (B2B), productos digitales propios (test, esquemas, planificadores) y afiliación a libros.

### V5 · ahorro · Gasto Bajo Cero
- Nombre: Gasto Bajo Cero
- Promesa: bajar los gastos fijos de casa (luz, gas, agua, telefonía, seguros del hogar y compra) con revisiones de 10 minutos y cuentas hechas con números reales.
- Público: adultos de 25-55 años en España que gestionan las facturas de su casa: familias, personas que viven solas y pisos compartidos.
- Tono: español de España, práctico y cercano, sin alarmismo, tuteo; cada consejo con un ejemplo calculado y sus supuestos.
- Temas prohibidos:
  - Recomendar o comparar productos de inversión, criptoactivos, acciones o fondos (criterios de la CNMV sobre recomendaciones de inversión).
  - Recomendar préstamos, tarjetas, hipotecas u otros productos bancarios concretos (Circular 4/2020 del Banco de España).
  - Prometer ahorros garantizados («ahorra 500 €»): solo ejemplos con supuestos explícitos.
  - Afirmar ayudas, bono social, tarifas reguladas o requisitos sin fuente oficial enlazada y fechada (BOE, CNMC, ministerio).
  - Rankings de comercializadoras o comparadores sin metodología pública o sin declarar la comisión.
  - Usar facturas o datos personales reales sin permiso.
- Cumplimiento: precios y tarifas con fecha y fuente (CNMC, comercializadora, BOE); comisiones de comparadores y comercializadoras declaradas en la propia pieza; afiliación, patrocinio e IA siempre declarados (KB-NORMATIVA-PUBLICIDAD); toda pieza pública tiene un aprobador humano identificado.
- Ingresos: afiliación a comparadores y comercializadoras (pago por contrato), afiliación de productos de hogar, plantillas de presupuesto doméstico, patrocinios y acuerdos B2B.

### V6 · ia · Cognition Workers
- Nombre: Cognition Workers
- Promesa: enseñar a profesionales y equipos a trabajar con IA en tareas reales (correo, documentos, atención al cliente, informes y agentes) con casos paso a paso y el tiempo ahorrado medido.
- Público: profesionales, mandos y responsables de operaciones de empresas de servicios en España con equipos de 10-50 personas, y consultores. No es el público de Pymetódica (autónomos y micropymes de 1-10 personas centrados en la gestión administrativa).
- Tono: español de España, técnico pero llano, tuteo; demostraciones reales y honestas con los límites de la IA.
- Temas prohibidos:
  - Prometer resultados, ahorros o la sustitución de empleos de forma garantizada.
  - Animar a introducir datos personales, confidenciales o de clientes en herramientas sin base legal ni acuerdo de tratamiento (RGPD).
  - Atribuir a una herramienta capacidades, precios o resultados no probados por nosotros.
  - Mostrar usos de alto riesgo del Reglamento (UE) 2024/1689 de IA (selección de personal, evaluación de solvencia, etc.) sin advertir de sus obligaciones.
  - Recomendar herramientas por su comisión ocultando alternativas o sus contras.
  - Sugerir relación con Cognition AI, Devin u otras marcas con nombre parecido: no existe ninguna.
  - Clonar la voz o la imagen de personas reales sin permiso.
- Cumplimiento: capacidades y precios de herramientas con fecha de prueba y enlace; referencias al Reglamento de IA y al RGPD con enlace oficial; contenido generado con IA etiquetado; afiliación y patrocinio siempre declarados (KB-NORMATIVA-PUBLICIDAD); toda pieza pública tiene un aprobador humano identificado.
- Ingresos: B2B (talleres, implantación de agentes con CWP, consultoría), cursos y plantillas de flujos, afiliación a software de IA y patrocinios.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/ahorro/conocimiento/06-seguridad-etica|06-seguridad-etica]]
- [[paquetes/2bajocero/conocimiento_departamentos/empleo/skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/organizacion/01-empresa|01-empresa]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/organizacion/marca|marca]]
