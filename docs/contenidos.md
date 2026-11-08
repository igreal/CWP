# MCP de contenidos

`mcp-contenidos` proporciona herramientas para organizar series, piezas, cuentas y publicaciones. La base SQLite está en `CONTENIDOS_DIR/<empresa>/contenidos.db` (por defecto `/data/contenidos`); el despliegue principal monta sus datos en `datos/contenidos`. El servidor registra y prepara publicaciones, pero no llama a las API de redes: los adaptadores de una fase posterior informarán el resultado mediante `publicacion_registrar_resultado`.

## Aislamiento

El departamento no es un argumento de ninguna tool. CWP inyecta `cwp_ctx.dept` desde el run que la invoca; `tenant_ctx.department_id()` lo valida y se usa como `vertical` en cada registro y consulta. Todas las tools necesitan empresa y departamento en el contexto. Un id de otra vertical se trata como inexistente y no revela si existe.

Las cuentas tienen unicidad de `plataforma` y `handle` en toda la empresa, por lo que una cuenta no puede asignarse a dos departamentos. El interruptor de parada de publicaciones también es global a la empresa. Cada departamento solo puede listar y operar sus propias piezas, series, cuentas y publicaciones.

## Flujo e invariantes

- Las piezas avanzan `idea → guion → producida → qa → aprobada → programada → publicada → medida`, un paso cada vez. Una QA fallida permite volver de `qa` a `producida`; se puede descartar desde cualquier estado salvo `publicada` o `medida`.
- Cada cambio de estado añade proveniencia. Para aprobar una pieza debe tener QA aprobado y la etiqueta de IA; se registra quién aprobó y cuándo.
- `publicacion_preparar` exige aprobación completa, cuenta activa, cuota disponible, interruptor global abierto y una variante no usada en la empresa. Repetir la preparación para la misma pieza y cuenta devuelve la publicación existente.
- Las variantes se comparan con SHA-256 después de normalizar mayúsculas/minúsculas y espacios. La cuota se calcula en UTC sobre publicaciones programadas o publicadas.
- Una identidad de red que no coincide con la cuenta bloquea la publicación. Tres fallos consecutivos pausan la cuenta; un resultado exitoso reinicia el contador.
- `publicacion_detener_todo` bloquea preparaciones y oculta destinos hasta `publicacion_reanudar_todo`.

Plataformas admitidas: `instagram`, `facebook`, `tiktok`, `telegram`, `youtube` y `wordpress`. Los formatos de pieza son texto libre.
