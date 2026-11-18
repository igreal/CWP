---
id: SK-PUNTUAR-IDEA
tipo: skill
nombre: Puntuar una idea
categoria: Ideación
version: 3.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-01]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: [MCP-WORDPRESS]
---

# SK-PUNTUAR-IDEA · Puntuar una idea · Cognition Workers

## Descripción
Decide con una rúbrica fija si una ficha de idea de Cognition Workers pasa a Pendiente, se queda en Borrador o va al Radar, y deja escrito el porqué para poder calibrar la rúbrica con los resultados.

## Cuándo usarla
Para cada ficha que entregan SK-INVESTIGAR-TEMAS o el Radar de DW-12, y al revisar los Borrador.

## Entradas
- Ficha de idea con sus señales, KB-MARCA, KB-PILARES y KB-SEGURIDAD-ETICA
- Conclusiones de analítica (registro_listar(tipo="conclusion"))

## Procedimiento
1. Puertas eliminatorias, antes de puntuar: si la idea cae en capacidad, precio o resultado no probado por nosotros con fecha; datos personales, confidenciales o de clientes en una herramienta sin base legal; prometer ahorro o sustitución de empleos; uso de alto riesgo del Reglamento de IA sin advertir obligaciones; herramienta recomendada por comisión sin declararla; sugerir relación con Cognition AI, Devin u otras marcas parecidas; clonar voces o imágenes de personas reales sin permiso, se descarta (o se reformula y se vuelve a puntuar) y se anota el motivo en el Radar.
2. Duplicados: wp_buscar_entradas y backlog_listar(texto=<palabra clave o tema>). Si ya existe una pieza que responde a la misma búsqueda, la idea se convierte en «Actualización: <título>» o se descarta para evitar canibalización.
3. Puntúa de 0 a 3 cada criterio (0 nada, 1 débil, 2 claro, 3 excepcional), con este peso: Demanda ×3 (volumen e intensidad de las señales); Encaje con la promesa y el público de Cognition Workers ×2; Demostrable (lo hemos probado nosotros, con fecha y resultado medido) ×3; Diferenciación (lo hacemos claramente mejor que lo publicado) ×2; Oportunidad temporal ×2 (lanzamiento en las últimas 72 h ya probado, o fecha regulatoria en las próximas 4 semanas); Potencial de ingreso ×2 (talleres B2B, implantación de agentes con CWP, consultoría, cursos y plantillas, afiliación a software de IA declarada, patrocinios); Coste de producción ×1 (inverso: 3 = barato).
4. Calcula la nota sobre 100: suma ponderada dividida por 45 y multiplicada por 100, redondeada.
5. Decide: 70 o más → Pendiente; 50-69 → Borrador, con lo que falta para subir (dato, fuente, ángulo); menos de 50 → Radar con decisión «Vigilar» (si la señal puede crecer) o «Descartar».
6. Desempate entre ideas con la misma nota: gana la que tiene prueba propia con un caso de equipo y, después, la que lleva a un taller o implantación B2B.
7. Temas sensibles (empleo y despidos por IA, vigilancia de trabajadores, decisiones automatizadas sobre personas, menores, deepfakes): como mucho Borrador, y notificar_usuario a HUM-02 con la ficha; solo pasan a Pendiente con su visto bueno.
8. Anota en «Notas del Director Creativo»: nota, desglose por criterio, criterio más débil, ángulo, ganchos y fecha de caducidad.

## Salidas
- Nota sobre 100 con desglose y decisión (Pendiente, Borrador, Vigilar o Descartar) con motivo

## done_when
Cada ficha recibida tiene nota, desglose y decisión escritas en el backlog o en el Radar.

## Validaciones y guardarraíles
- No se sube la nota de Demanda sin señal con URL; la intención comercial no compensa la falta de demanda.
- La puerta eliminatoria no se puntúa ni se negocia: o se reformula o se descarta.
- Calibración mensual: compara las notas con las métricas (registro_listar(tipo="metrica")) y propone a HUM-02 ajustar los pesos si la rúbrica no predice lo que funciona.
- Nada se inventa: todo dato procede del backlog, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-WORDPRESS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/conocimiento_departamentos/ia/skills/SK-VIGILAR-TENDENCIAS|SK-VIGILAR-TENDENCIAS]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
