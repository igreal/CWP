---
id: KB-ORG-03
tipo: conocimiento-global
nombre: Puestos humanos (job descriptions)
version: 2.0.0
estado: vigente
ambito: todos los agentes
---

# Puestos humanos

Las personas **deciden, aprueban, firman y responden** ante lectores, marcas, redes de afiliación y plataformas. Cada una es usuaria de CWP: en **Mi inbox** recibe las aprobaciones, dudas y avisos de los agentes que supervisa, y en **Supervisión → Mensajería** ve y puede intervenir el tráfico entre agentes. Al arrancar, todos los puestos internos los ocupa la dirección; se reasignan desde Organización → Organigrama o en `config.yaml`.

---

## HUM-01 · Dirección General y Editor Responsable

- Responsable legal y editorial de Subacuático (prestador del servicio de la sociedad de la información) y titular de las cuentas de afiliación y de las plataformas.
- Fija la estrategia, los objetivos de audiencia e ingresos y el presupuesto de IA y herramientas.
- Firma los acuerdos con marcas y redes de afiliación; aprueba tarifas y la política de contenido patrocinado.
- Segunda instancia en retiradas de contenido, reclamaciones, crisis de reputación y vetos de calidad.
- Autoriza, con HUM-06, el paso del modo de publicación privado al público.
- KPIs: ingresos totales, crecimiento de audiencia, coste de producción por pieza.

## HUM-02 · Dirección Creativa y Editorial

- Dueña de la línea editorial, la voz de marca (`KB-GUIA-ESTILO`) y la estética (`KB-GUIA-VISUAL`).
- Supervisa DW-00, DW-01, DW-03 y DW-04. Revisa cada semana una muestra del backlog y de las piezas, corrige el rumbo de los temas y aprueba cambios en guías y plantillas.
- Decide los temas sensibles (accidentes, medicina del buceo, conservación polémica) y las piezas de opinión.
- KPIs: piezas publicadas/mes, tasa de devolución en revisión, tiempo medio de producción, calidad percibida.

## HUM-03 · Calidad, Marca y Cumplimiento

- Responsable de que nada publicado incumpla la ley (publicidad, consumo, propiedad intelectual, protección de datos, IA), las normas de cada plataforma ni los principios de seguridad y ética del buceo.
- Supervisa DW-05 y DW-11. Resuelve las dudas que escalan y los **vetos**; revisa por muestreo las piezas aprobadas por DW-05.
- Mantiene `KB-NORMATIVA-PUBLICIDAD`, `KB-SEGURIDAD-ETICA` y la lista de comprobación de calidad; coordina con HUM-07 las consultas técnicas.
- Gestiona las reclamaciones de derechos y las retiradas (SOP-10).
- KPIs: incidencias de cumplimiento (objetivo 0), reclamaciones, avisos de plataformas.

## HUM-04 · Publicación, Canales y Comunidad

- Dueño de los canales (blog, YouTube, Instagram, TikTok), de su calendario y de la relación con la comunidad.
- Supervisa DW-02, DW-06 y DW-10. **Aprueba la programación de cada pieza** (Mi inbox → acción) y las respuestas públicas sensibles.
- Mantiene las buenas prácticas por canal (`KB-CANALES`): horarios, formatos, frecuencia.
- Atiende las incidencias de cuentas (bloqueos, verificación, avisos de derechos de autor de la plataforma).
- KPIs: publicaciones a tiempo, crecimiento de seguidores, interacción, vistas.

## HUM-05 · Afiliación y Alianzas Comerciales

- Da de alta Subacuático en los programas de afiliación (equipo y viajes), negocia condiciones y mantiene `datos/subacuatico/afiliados/programas.yaml` (identificadores, activo/inactivo).
- Supervisa DW-08 y DW-09. Aprueba los compromisos con marcas antes de que entren en planificación (canal `compromisos-marca` con aprobación) y las propuestas comerciales que salen en borrador.
- Descarga mensualmente los informes de las redes a `afiliados/informes/` para que DW-08 los importe.
- KPIs: ingresos de afiliación, EPC (ingreso por clic), ingresos por patrocinio, enlaces rotos (objetivo 0).

## HUM-06 · Datos, Plataforma IA y Automatización

- Administra CWP, los modelos de IA y su gasto, los conectores MCP y sus credenciales (Google, WordPress, Instagram, TikTok, Pexels).
- Supervisa DW-07. Aprueba cambios de prompts, skills, permisos, niveles de autonomía y tareas programadas.
- Controla el **modo de publicación** (`SUBACUATICO_MODO_PUBLICACION`) y los guardarraíles de la mensajería entre agentes.
- Punto de contacto de protección de datos (comentarios, correos de marcas, analítica).
- KPIs: disponibilidad de los conectores, coste de IA por pieza, incidencias de agentes.

## HUM-07 · Asesor Técnico-Científico de Buceo (externo)

- Instructor de buceo en activo y/o biólogo marino colaborador, bajo convenio. No es usuario de CWP: recibe consultas por correo que prepara DW-11 y responde a HUM-03.
- Valida las piezas de técnica, seguridad, medicina del buceo, fauna y conservación cuando DW-11 o DW-05 lo piden.
- Tiene derecho a vetar una pieza por seguridad; el veto solo lo levanta HUM-01 con justificación registrada.

## Terceros (no son usuarios de CWP)

Lectores y seguidores, marcas y agencias, redes y programas de afiliación (Amazon, Awin, Booking, GetYourGuide, Civitatis, LiveAboard…), centros de buceo y operadores, plataformas (Google, Meta, TikTok), fotógrafos y bancos de imágenes. Los agentes solo preparan borradores dirigidos a ellos.

## Sustituciones

| Ausente | Sustituto | Limitación |
|---|---|---|
| HUM-01 | HUM-02 | No firma acuerdos ni cambia el modo de publicación |
| HUM-02 | HUM-01 | — |
| HUM-03 | HUM-01 | Los vetos se mantienen hasta su vuelta salvo urgencia legal |
| HUM-04 | HUM-02 | Solo piezas sin patrocinio |
| HUM-05 | HUM-01 | No se aceptan compromisos nuevos |
| HUM-06 | HUM-01 | Sin cambios de permisos ni de autonomía |

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/07-normativa-publicidad|07-normativa-publicidad]]
- [[paquetes/subacuatico/paquete/04-conocimiento/10-kpis|10-kpis]]
