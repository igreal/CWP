# MCP de contenidos

`mcp-contenidos` proporciona herramientas para organizar series, piezas, cuentas y publicaciones, y es el **backlog editorial** de los departamentos de contenidos (sustituye a Google Sheets desde CWP 9.0: ver `paquetes/2bajocero/kit-base/paquete/04-conocimiento/02-backlog.md`). La base SQLite está en `CONTENIDOS_DIR/<empresa>/contenidos.db` (por defecto `/data/contenidos`); el despliegue principal monta sus datos en `datos/contenidos`. El servidor registra y prepara publicaciones, pero no llama a las API de redes: los adaptadores de una fase posterior informarán el resultado mediante `publicacion_registrar_resultado`.

## Aislamiento

El departamento no es un argumento de ninguna tool. CWP inyecta `cwp_ctx.dept` desde el run que la invoca; `tenant_ctx.department_id()` lo valida y se usa como `vertical` en cada registro y consulta. Todas las tools necesitan empresa y departamento en el contexto. Un id de otra vertical se trata como inexistente y no revela si existe.

Las cuentas tienen unicidad de `plataforma` y `handle` en toda la empresa, por lo que una cuenta no puede asignarse a dos departamentos. El interruptor de parada de publicaciones también es global a la empresa. Cada departamento solo puede listar y operar sus propias piezas, series, cuentas y publicaciones.

## Flujo e invariantes

- Las piezas nacen en `borrador` o `idea` y avanzan `borrador → idea → guion → producida → qa → aprobada → programada → publicada → medida`, un paso cada vez. Una QA fallida permite volver de `qa` a `producida`; se puede descartar desde cualquier estado salvo `publicada` o `medida`.
- Cada cambio de estado añade proveniencia. Para aprobar una pieza debe tener QA aprobado y la etiqueta de IA; se registra quién aprobó y cuándo.
- `publicacion_preparar` exige aprobación completa, cuenta activa, cuota disponible, interruptor global abierto y una variante no usada en la empresa. Repetir la preparación para la misma pieza y cuenta devuelve la publicación existente.
- Las variantes se comparan con SHA-256 después de normalizar mayúsculas/minúsculas y espacios. La cuota se calcula en UTC sobre publicaciones programadas o publicadas.
- Una identidad de red que no coincide con la cuenta bloquea la publicación. Tres fallos consecutivos pausan la cuenta; un resultado exitoso reinicia el contador.
- `publicacion_detener_todo` bloquea preparaciones y oculta destinos hasta `publicacion_reanudar_todo`.

Plataformas admitidas: `instagram`, `facebook`, `tiktok`, `telegram`, `youtube` y `wordpress`. Los formatos de pieza son texto libre.

## Backlog editorial (9.0)

- **Código legible**: `pieza_crear` asigna `<PREFIJO>-AAAA-nnnn`, correlativo por año y departamento. El prefijo (2-5 letras) lo fija `contenidos_configurar` (control `prefijo:<dept>`); es único en la empresa y no cambia si ya hay piezas con código. Todas las tools de pieza aceptan id o código. El MCP de medios usa el mismo código para la carpeta `piezas/<código>`.
- **Campos**: columnas `codigo`, `prioridad` (alta/media/baja), `fecha_prevista`, `responsable`; el resto en `datos` (JSON). `pieza_actualizar` fusiona `datos` (null borra) y deja proveniencia `actualizacion`; `pieza_cambiar_estado` admite `responsable`. Una QA KO suma `datos.devoluciones` y guarda `datos.observaciones_revision`; volver de `qa` a `producida` reabre la QA.
- **Lectura**: `backlog_listar` (varios estados, prioridad, responsable, rango de fechas, texto, orden reciente/prioridad/fecha/actualizacion; se llama así para no chocar con `pieza_listar` del MCP de medios) y `backlog_resumen` (conteos, ideas listas, días cubiertos, huecos, atascadas > 48 h). Cada pieza incluye `estado_editorial` (Borrador, Pendiente, Planificado, Pendiente de Revisión, En revisión, Devuelto, Revisado, Aprobado, Programado, Publicado, Descartado), que usa el seguimiento de procesos del [[SOP-01]].
- **Registros** (tabla `registros`): `registro_guardar`/`registro_actualizar`/`registro_listar` con `tipo` = `emision`, `compromiso` (código `MAR-AAAA-nnnn`), `metrica`, `conclusion` o `radar`. Con `clave` el alta es idempotente (fusiona datos y estado).
- **Migración**: al abrir una BD anterior se añaden las columnas nuevas (`ALTER TABLE`) y los índices; las piezas antiguas quedan sin código.

## Notas relacionadas
- [[cwp-5.0]]
- [[multiempresa]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/2bajocero/kit-base/paquete/04-conocimiento/02-backlog|02-backlog]]
