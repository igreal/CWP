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

# SK-MANTENER-BACKLOG · Mantener el backlog ≥ 10 días · Cognition Workers

## Descripción
Da de alta en el backlog de Cognition Workers las ideas que pasan a Pendiente, cuida la reserva, la mezcla de pilares y la caducidad, y agrupa ideas en series y derivadas para producir más con menos.

## Cuándo usarla
A diario, después de puntuar; y siempre que la reserva de Pendiente baje de 10.

## Entradas
- Ideas puntuadas (SK-PUNTUAR-IDEA)
- KB-BACKLOG y KB-PILARES

## Procedimiento
1. sheets_consultar del backlog: cuenta las Pendiente y los días con piezas Planificado de los próximos 10 días.
2. Caducidad: las ideas de lanzamiento caducan a los 7 días; las comparativas y precios, a los 90 días o si cambia la versión. Marca Descartado (con motivo) o convierte en «Actualización» las caducadas.
3. Mezcla del mes: 40 % casos de uso paso a paso con tiempo medido, 30 % herramientas probadas con fecha (afiliación declarada), 30 % gobierno y riesgos (RGPD, Reglamento de IA, adopción en equipo). Si un bloque se desvía más de 10 puntos, prioriza ideas del bloque que falta.
4. Series: agrupa ideas que comparten formato o pilar en series reconocibles (por ejemplo, «Caso real en 3 pasos», «Herramienta a prueba», «IA sin riesgos»); con MCP-CONTENIDOS, serie_listar y asigna la serie.
5. ID: calcula el siguiente CGW-<año>-nnnn (el mayor número del año en el backlog más 1).
6. sheets_anexar_fila con todas las columnas de ideación de KB-BACKLOG: ID, Fecha alta, Estado Pendiente, Prioridad, Tema, Título propuesto, Tipo de pieza, Categoría (pilar), Palabra clave, Intención, Afiliación, Programas, Fuente / insight (señales con URL) y Notas del Director Creativo (nota, ángulo, ganchos y caducidad).
7. Con MCP-CONTENIDOS: pieza_crear(titulo, formato, serie_id, datos_json con id_backlog, pilar, señales, ganchos, nota y caducidad) y anota el id de la pieza en Notas.
8. Derivadas: para cada pieza principal, propone en Notas sus derivadas (plantilla o prompt descargable, short de la demo, carrusel de los pasos, guion de taller B2B).
9. Borrador con más de 14 días: complétalos con el dato que faltaba o pásalos a Descartado con motivo.
10. Avisa a DW-02 con enviar_mensaje de las nuevas Pendiente, por orden de caducidad.

## Salidas
- Filas nuevas en el backlog (y piezas en estado idea en MCP-CONTENIDOS)
- Aviso a DW-02

## done_when
Hay al menos 10 ideas Pendiente de Cognition Workers, 10 días cubiertos con Planificado o Pendiente fechables, la mezcla del mes dentro de ±10 puntos y se ha avisado a DW-02 de las nuevas.

## Validaciones y guardarraíles
- Nunca borrar filas; lo que no se hace pasa a Descartado con motivo.
- Una palabra clave principal por pieza: no dos piezas para la misma búsqueda.
- No se da de alta nada que no haya superado las puertas eliminatorias de SK-PUNTUAR-IDEA (capacidad, precio o resultado no probado por nosotros con fecha; datos personales, confidenciales o de clientes en una herramienta sin base legal; prometer ahorro o sustitución de empleos; uso de alto riesgo del Reglamento de IA sin advertir obligaciones; herramienta recomendada por comisión sin declararla; sugerir relación con Cognition AI, Devin u otras marcas parecidas; clonar voces o imágenes de personas reales sin permiso).
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-CONTENIDOS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.
