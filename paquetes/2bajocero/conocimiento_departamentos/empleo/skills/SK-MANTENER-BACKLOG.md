---
id: SK-MANTENER-BACKLOG
tipo: skill
nombre: Mantener el backlog ≥ 10 días
categoria: Ideación
version: 3.0.0
estado: publicado
riesgo: medio
usada_por: [DW-01]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-CONTENIDOS]
---

# SK-MANTENER-BACKLOG · Mantener el backlog ≥ 10 días · Empleo Público Claro

## Descripción
Da de alta en el backlog de Empleo Público Claro las ideas que pasan a Pendiente, cuida la reserva, la mezcla de pilares y la caducidad, y agrupa ideas en series y derivadas para producir más con menos.

## Cuándo usarla
A diario, después de puntuar; y siempre que la reserva de Pendiente baje de 10.

## Entradas
- Ideas puntuadas (SK-PUNTUAR-IDEA)
- KB-BACKLOG y KB-PILARES

## Procedimiento
1. sheets_consultar del backlog: cuenta las Pendiente y los días con piezas Planificado de los próximos 10 días.
2. Caducidad: las convocatorias caducan al cerrarse el plazo de instancias (pasan a «próximos pasos»); los tests y esquemas, si cambia el temario oficial. Marca Descartado (con motivo) o convierte en «Actualización» las caducadas.
3. Mezcla del mes: 40 % convocatorias y plazos explicados con enlace oficial, 30 % preparación (tests, esquemas, técnica de estudio), 30 % orientación (qué oposición elegir, requisitos, sueldos con fuente). Si un bloque se desvía más de 10 puntos, prioriza ideas del bloque que falta.
4. Series: agrupa ideas que comparten formato o pilar en series reconocibles (por ejemplo, «Convocatoria del día», «Test de 5», «Elige tu oposición»); con MCP-CONTENIDOS, serie_listar y asigna la serie.
5. ID: calcula el siguiente EPC-<año>-nnnn (el mayor número del año en el backlog más 1).
6. sheets_anexar_fila con todas las columnas de ideación de KB-BACKLOG: ID, Fecha alta, Estado Pendiente, Prioridad, Tema, Título propuesto, Tipo de pieza, Categoría (pilar), Palabra clave, Intención, Afiliación, Programas, Fuente / insight (señales con URL) y Notas del Director Creativo (nota, ángulo, ganchos y caducidad).
7. Con MCP-CONTENIDOS: pieza_crear(titulo, formato, serie_id, datos_json con id_backlog, pilar, señales, ganchos, nota y caducidad) y anota el id de la pieza en Notas.
8. Derivadas: para cada pieza principal, propone en Notas sus derivadas (test en Telegram, esquema en carrusel, short del dato clave con enlace, planificador descargable).
9. Borrador con más de 14 días: complétalos con el dato que faltaba o pásalos a Descartado con motivo.
10. Avisa a DW-02 con enviar_mensaje de las nuevas Pendiente, por orden de caducidad.

## Salidas
- Filas nuevas en el backlog (y piezas en estado idea en MCP-CONTENIDOS)
- Aviso a DW-02

## done_when
Hay al menos 10 ideas Pendiente de Empleo Público Claro, 10 días cubiertos con Planificado o Pendiente fechables, la mezcla del mes dentro de ±10 puntos y se ha avisado a DW-02 de las nuevas.

## Validaciones y guardarraíles
- Nunca borrar filas; lo que no se hace pasa a Descartado con motivo.
- Una palabra clave principal por pieza: no dos piezas para la misma búsqueda.
- No se da de alta nada que no haya superado las puertas eliminatorias de SK-PUNTUAR-IDEA (número de plazas, fecha, requisito o temario sin enlace a la convocatoria oficial; previsión o rumor presentado como oficial; prometer aprobar o plaza segura; asesoramiento jurídico de un caso concreto (recursos, impugnaciones); academia recomendada por comisión sin declararla).
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-CONTENIDOS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.
