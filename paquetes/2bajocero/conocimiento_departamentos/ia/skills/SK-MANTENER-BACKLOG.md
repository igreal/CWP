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

# SK-MANTENER-BACKLOG · Mantener el backlog ≥ 10 días · Cognition Workers

## Descripción
Da de alta en el backlog de Cognition Workers las ideas que pasan a Pendiente, cuida la reserva, la mezcla de pilares y la caducidad, y agrupa ideas en series y derivadas para producir más con menos.

## Cuándo usarla
A diario, después de puntuar; y siempre que la reserva de Pendiente baje de 10.

## Entradas
- Ideas puntuadas (SK-PUNTUAR-IDEA)
- KB-BACKLOG y KB-PILARES

## Procedimiento
1. backlog_resumen: ideas_listas (Pendiente) y días cubiertos con piezas Planificado de los próximos 10 días; backlog_listar(estado="idea,borrador", orden="fecha") para ver la reserva.
2. Caducidad: las ideas de lanzamiento caducan a los 7 días; las comparativas y precios, a los 90 días o si cambia la versión. Marca Descartado (con motivo) o convierte en «Actualización» las caducadas.
3. Mezcla del mes: 40 % casos de uso paso a paso con tiempo medido, 30 % herramientas probadas con fecha (afiliación declarada), 30 % gobierno y riesgos (RGPD, Reglamento de IA, adopción en equipo). Si un bloque se desvía más de 10 puntos, prioriza ideas del bloque que falta.
4. Series: agrupa ideas que comparten formato o pilar en series reconocibles (por ejemplo, «Caso real en 3 pasos», «Herramienta a prueba», «IA sin riesgos»); con [[MCP-CONTENIDOS]], serie_listar y asigna la serie.
5. Código: lo asigna pieza_crear (CGW-<año>-nnnn, «Prefijo de piezas» de KB-MARCA); no lo calcules. Si responde que falta el prefijo, contenidos_configurar(prefijo="CGW") y repite.
6. pieza_crear con los campos de ideación de KB-BACKLOG: titulo (título propuesto), formato (tipo de pieza), estado "idea" (Pendiente), prioridad, responsable "DW-02", serie_id y datos_json con tema, categoria (pilar), palabra_clave, intencion, afiliacion, programas, fuente (señales con URL) y notas (nota, ángulo, ganchos y caducidad).
7. Guarda la nota y el desglose de SK-PUNTUAR-IDEA en datos.puntuacion (en el datos_json del alta o con pieza_actualizar).
8. Derivadas: para cada pieza principal, propone en Notas sus derivadas (plantilla o prompt descargable, short de la demo, carrusel de los pasos, guion de taller B2B).
9. Borrador con más de 14 días (backlog_listar(estado="borrador", orden="actualizacion")): complétalos con el dato que faltaba (pieza_actualizar) y pásalos a Pendiente, o a descartada con motivo (pieza_cambiar_estado).
10. Avisa a DW-02 con enviar_mensaje de las nuevas Pendiente, por orden de caducidad.

## Salidas
- Piezas nuevas en estado idea en el backlog (MCP-CONTENIDOS)
- Aviso a DW-02

## done_when
Hay al menos 10 ideas Pendiente de Cognition Workers, 10 días cubiertos con Planificado o Pendiente fechables, la mezcla del mes dentro de ±10 puntos y se ha avisado a DW-02 de las nuevas.

## Validaciones y guardarraíles
- Nunca borrar piezas; lo que no se hace pasa a descartada con motivo.
- Una palabra clave principal por pieza: no dos piezas para la misma búsqueda.
- No se da de alta nada que no haya superado las puertas eliminatorias de SK-PUNTUAR-IDEA (capacidad, precio o resultado no probado por nosotros con fecha; datos personales, confidenciales o de clientes en una herramienta sin base legal; prometer ahorro o sustitución de empleos; uso de alto riesgo del Reglamento de IA sin advertir obligaciones; herramienta recomendada por comisión sin declararla; sugerir relación con Cognition AI, Devin u otras marcas parecidas; clonar voces o imágenes de personas reales sin permiso).
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[MCP-CONTENIDOS]]
