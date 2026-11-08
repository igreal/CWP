---
id: MCP-CONTENIDOS
tipo: mcp
nombre: Contenidos 2bajocero
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-contenidos:8128/sse
requiere_aprobacion: no
---

# MCP-CONTENIDOS · Gestión de contenidos

## Propósito

Gestiona el backlog editorial (series, piezas y registros: calendario, compromisos, métricas, conclusiones y radar), las cuentas y las publicaciones como estado interno de la empresa. Sustituye a las hojas de cálculo: ver `KB-BACKLOG`. El departamento se toma del `cwp_ctx` de la llamada; no se pasa como argumento.

## Origen e implementación

- **Implementación**: Servidor propio `mcp-servers/servers/contenidos_server.py`; almacén SQLite por empresa.
- **Endpoint en CWP**: `http://mcp-contenidos:8128/sse` (servicio `mcp-contenidos`).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `contenidos_configurar` | Fija el prefijo de los códigos de pieza del departamento (KB-MARCA) | No | write |
| `serie_crear` | Crea una serie de contenidos | No | write |
| `serie_listar` | Lista las series del departamento | No | read |
| `pieza_crear` | Da de alta una pieza (idea o borrador) con código `<PREFIJO>-AAAA-nnnn` | No | write |
| `pieza_actualizar` | Cambia campos de una pieza sin tocar su estado | No | write |
| `pieza_ver` | Consulta una pieza, su proveniencia y sus publicaciones | No | read |
| `backlog_listar` | Consulta el backlog con filtros (estados, prioridad, responsable, fechas, texto) y orden | No | read |
| `backlog_resumen` | Piezas por estado, ideas listas, días cubiertos, huecos y atascos | No | read |
| `pieza_cambiar_estado` | Avanza o descarta una pieza según la máquina de estados | No | write |
| `pieza_registrar_qa` | Registra el resultado de QA de una pieza | No | write |
| `pieza_marcar_etiqueta_ia` | Marca la etiqueta de contenido generado con IA | No | write |
| `pieza_aprobar` | Aprueba una pieza que superó QA y tiene la etiqueta de IA | Sí | write |
| `pieza_registrar_proveniencia` | Añade proveniencia de prompt, recurso o modelo | No | write |
| `cuenta_registrar` | Registra una cuenta de publicación | No | write |
| `cuenta_listar` | Lista las cuentas del departamento | No | read |
| `cuenta_pausar` | Pausa una cuenta del departamento | No | write |
| `cuenta_reanudar` | Reanuda una cuenta y limpia su racha de errores | No | write |
| `publicacion_detener_todo` | Activa el interruptor global de publicación de la empresa | No | write |
| `publicacion_reanudar_todo` | Desactiva el interruptor global de publicación de la empresa | No | write |
| `listar_destinos` | Lista las cuentas activas del departamento con cuota disponible | No | read |
| `publicacion_preparar` | Prepara una publicación tras validar aprobación, cuenta, cuota y guardarraíles | No | write |
| `publicacion_verificar_identidad` | Comprueba que la identidad observada coincide con la cuenta | No | write |
| `publicacion_registrar_resultado` | Registra el resultado informado por un adaptador | No | write |
| `publicacion_listar` | Lista las publicaciones del departamento | No | read |
| `contenidos_estado` | Resume piezas, cuentas e interruptor global | No | read |
| `registro_guardar` | Guarda un registro (emision, compromiso, metrica, conclusion, radar); idempotente con clave | No | write |
| `registro_actualizar` | Cambia estado, fecha o datos de un registro | No | write |
| `registro_listar` | Lista registros de un tipo con filtros | No | read |

`read` = consulta · `write` = cambia estado interno. Ninguna tool publica directamente en una plataforma; los adaptadores externos informan aquí de sus resultados.

## Seguridad

- Todas las llamadas requieren empresa y departamento en `cwp_ctx`; las consultas departamentales quedan aisladas por departamento.
- Las cuentas y el interruptor de parada son únicos y globales por empresa.
- Una variante aprobada se prepara una sola vez por cuenta; los estados de aprobación, identidad, cuota y parada son guardarraíles.
