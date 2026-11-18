---
id: SK-MANTENER-BACKLOG
tipo: skill
nombre: Mantener el backlog ≥ 10 días
categoria: Ideación
version: 3.0.0
estado: publicado
riesgo: medio
usada_por: [DW-01]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: []
---

# SK-MANTENER-BACKLOG · Mantener el backlog ≥ 10 días · Pymetódica

## Descripción
Da de alta en el backlog de Pymetódica las ideas que pasan a Pendiente, cuida la reserva, la mezcla de pilares y la caducidad, y agrupa ideas en series y derivadas para producir más con menos.

## Cuándo usarla
A diario, después de puntuar; y siempre que la reserva de Pendiente baje de 10.

## Entradas
- Ideas puntuadas (SK-PUNTUAR-IDEA)
- KB-BACKLOG y KB-PILARES

## Procedimiento
1. backlog_resumen: ideas_listas (Pendiente) y días cubiertos con piezas Planificado de los próximos 10 días; backlog_listar(estado="idea,borrador", orden="fecha") para ver la reserva.
2. Caducidad: las ideas atadas a un plazo caducan el día del plazo; las de cambio normativo, cuando entra en vigor (pasan a «cómo hacerlo ya»). Marca Descartado (con motivo) o convierte en «Actualización» las caducadas.
3. Mezcla del mes: 40 % rutinas y plantillas propias (orden semanal, cobros, tesorería), 30 % herramientas comparadas con contras (afiliación declarada), 30 % actualidad normativa explicada con fuente oficial. Si un bloque se desvía más de 10 puntos, prioriza ideas del bloque que falta.
4. Series: agrupa ideas que comparten formato o pilar en series reconocibles (por ejemplo, «Lunes en orden» (rutina semanal), «Plazo a la vista», «Herramienta a prueba»); con [[MCP-CONTENIDOS]], serie_listar y asigna la serie.
5. Código: lo asigna pieza_crear (PYM-<año>-nnnn, «Prefijo de piezas» de KB-MARCA); no lo calcules. Si responde que falta el prefijo, contenidos_configurar(prefijo="PYM") y repite.
6. pieza_crear con los campos de ideación de KB-BACKLOG: titulo (título propuesto), formato (tipo de pieza), estado "idea" (Pendiente), prioridad, responsable "DW-02", serie_id y datos_json con tema, categoria (pilar), palabra_clave, intencion, afiliacion, programas, fuente (señales con URL) y notas (nota, ángulo, ganchos y caducidad).
7. Guarda la nota y el desglose de SK-PUNTUAR-IDEA en datos.puntuacion (en el datos_json del alta o con pieza_actualizar).
8. Derivadas: para cada pieza principal, propone en Notas sus derivadas (plantilla, checklist en carrusel, short de 45 s con el paso clave, hilo en Telegram el día del plazo).
9. Borrador con más de 14 días (backlog_listar(estado="borrador", orden="actualizacion")): complétalos con el dato que faltaba (pieza_actualizar) y pásalos a Pendiente, o a descartada con motivo (pieza_cambiar_estado).
10. Avisa a DW-02 con enviar_mensaje de las nuevas Pendiente, por orden de caducidad.

## Salidas
- Piezas nuevas en estado idea en el backlog (MCP-CONTENIDOS)
- Aviso a DW-02

## done_when
Hay al menos 10 ideas Pendiente de Pymetódica, 10 días cubiertos con Planificado o Pendiente fechables, la mezcla del mes dentro de ±10 puntos y se ha avisado a DW-02 de las nuevas.

## Validaciones y guardarraíles
- Nunca borrar piezas; lo que no se hace pasa a descartada con motivo.
- Una palabra clave principal por pieza: no dos piezas para la misma búsqueda.
- No se da de alta nada que no haya superado las puertas eliminatorias de SK-PUNTUAR-IDEA (normativa, plazo o importe sin enlace oficial y fecha; respuesta a un caso fiscal, laboral o legal concreto (se reformula a guía general + «consúltalo con tu gestoría»); promesa de ahorro, ayuda o subvención garantizada; software recomendado sin contras ni alternativas).
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/pymes/skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/conocimiento_departamentos/pymes/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/04-conocimiento/02-backlog|02-backlog]]
