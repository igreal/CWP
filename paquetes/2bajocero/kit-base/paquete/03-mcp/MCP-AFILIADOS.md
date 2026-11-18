---
id: MCP-AFILIADOS
tipo: mcp
nombre: Afiliados (programas, catálogo, enlaces e ingresos)
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-afiliados:8125/sse
requiere_aprobacion: no
---

# MCP-AFILIADOS · Afiliados (programas, catálogo, enlaces e ingresos)

## Propósito
Programas de afiliación de equipo y viajes, catálogo de productos y destinos afiliables, enlaces con seguimiento por pieza y canal, comprobación de enlaces e ingresos por pieza.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/afiliados_server.py` con SQLite (`datos/<departamento>/afiliados/afiliados.db`) y `programas.yaml` que mantiene HUM-05. Importa los CSV de las redes desde `afiliados/informes/`.
- **Endpoint en CWP**: `http://mcp-afiliados:8125/sse` (servicio `mcp-afiliados` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `af_programas` | Programas de afiliación: activos o no, red, comisión y cookie orientativas, reglas y divulgación | No | read |
| `af_productos` | Catálogo de productos y destinos afiliables (lo mantiene DW-08) | No | read |
| `af_alta_producto` | Añade (o actualiza) un producto o destino al catálogo | No | write |
| `af_generar_enlace` | Enlace de afiliado con seguimiento <pieza>-<canal> | No | write |
| `af_enlaces` | Enlaces generados (por pieza, programa o estado: activo, roto, revisar) | No | read |
| `af_verificar_enlaces` | Comprueba que los productos y enlaces responden (404, agotado/no disponible) | No | write |
| `af_importar_ingresos` | Importa un informe CSV exportado de la red (déjalo en datos/<departamento>/afiliados/informes/) y atribuye cada comisión a pieza y canal por el subid | No | write |
| `af_informe` | Ingresos de afiliación agrupados por pieza, canal, programa o mes | No | read |
| `af_divulgacion` | Textos de divulgación obligatorios para un canal: afiliación, frases exigidas por cada programa (p. ej. Amazon), patrocinio («Publicidad · colaboración pagada con <marca>») y contenido generado con IA | No | read |
| `af_oportunidades` | Pistas comerciales para el Director Creativo: categorías y programas con más comisión, productos del catálogo sin pieza que los enlace y enlaces rotos que restan ingresos | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Solo genera enlaces de programas activos y de URLs del dominio del programa.
- Amazon: enlace directo con el tracking ID del canal (sin redirección propia).
- No publica nada: los enlaces se usan en los textos y las redirecciones se crean con MCP-WORDPRESS.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
