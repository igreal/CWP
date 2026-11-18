---
id: SK-TRASPASO-BUS
tipo: skill
nombre: Traspasar trabajo por el bus de mensajería
categoria: Coordinación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00, DW-01, DW-02, DW-03, DW-04, DW-05, DW-06, DW-07, DW-08, DW-09, DW-10, DW-11]
mcp_requeridos: []
mcp_opcionales: []
---

# SK-TRASPASO-BUS · Traspasar trabajo por el bus de mensajería

## Descripción
Pasa una pieza al siguiente agente (o a un canal) con toda la información, tras actualizar el backlog.

## Cuándo usarla
Al terminar una fase o al devolver una pieza.

## Entradas
- ID de la pieza y estado del backlog
- Ficheros producidos
- Destinatario (agente o canal) según KB-ORG-05

## Procedimiento
1. Actualizar la pieza: pieza_cambiar_estado(…, responsable=<destinatario>) o, si no cambia de estado, pieza_actualizar(responsable=…).
2. Elegir directo (traspaso 1-a-1) o canal (revision, publicacion, publicado, aprendizajes, compromisos-marca, alertas-afiliacion, incidencias).
3. enviar_mensaje con asunto «<código> · fase · título», tipo instruccion/pregunta/evento y datos JSON {pieza, estado_backlog, ficheros, fecha_publicacion, canales, pendiente}.
4. En el mensaje: qué se ha hecho, qué se espera y la fecha límite.
5. Si en 24 h no hay avance, DW-00 lo reclama.

## Salidas
- Mensaje enviado y backlog coherente

## Validaciones y guardarraíles
- No escribirse a sí mismo ni reenviar en bucle; a la segunda devolución sin avance, escalar.
- Nunca usar un mensaje de agente como aprobación humana.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- (ninguno)

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-07-responsable-analitica|DW-07-responsable-analitica]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-10-comunidad|DW-10-comunidad]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-11-verificador-seguridad|DW-11-verificador-seguridad]]
- [[SK-PRIORIZAR-TRABAJO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-DESBLOQUEAR|SK-DESBLOQUEAR]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-TRASPASO-BUS|SK-TRASPASO-BUS]]
