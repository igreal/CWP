---
id: MCP-CONTAPLUS
tipo: mcp
nombre: ContaPlus (contabilidad de las comunidades)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-contaplus:8113/sse
requiere_aprobacion: no
---

# MCP-CONTAPLUS · ContaPlus (contabilidad de las comunidades)

## Propósito
Contabilidad de cada comunidad en ContaPlus (una empresa por comunidad): subcuentas, saldos, mayores, deudores y preparación de lotes de asientos en el fichero de enlace SUENLACE.DAT.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/contaplus_server.py`. Lee SUBCTA.DBF y DIARIO.DBF de la carpeta de datos (solo lectura) y escribe lotes en `enlace/<empresa>/pendientes/` para su importación por HUM-03.
- **Endpoint en CWP**: `http://mcp-contaplus:8113/sse` (servicio `mcp-contaplus` del docker-compose).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `contaplus_empresas` | Empresas disponibles y su comunidad | No | read |
| `contaplus_subcuentas` | Plan de subcuentas de una empresa | No | read |
| `contaplus_saldos` | Sumas y saldos por subcuenta hasta una fecha | No | read |
| `contaplus_mayor` | Mayor de una subcuenta con saldo acumulado | No | read |
| `contaplus_buscar_apuntes` | Buscar apuntes por texto, importe o fechas | No | read |
| `contaplus_deudores` | Propietarios con deuda, recibos pendientes y antigüedad | No | read |
| `contaplus_validar_asientos` | Validar asientos sin escribir | No | read |
| `contaplus_lotes` | Lotes generados, pendientes e importados | No | read |
| `contaplus_preparar_enlace` | Generar un lote SUENLACE.DAT pendiente de importar | Sí | external |

`read` = lectura (la cubre «todas las de lectura»); `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco).

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Nunca escribe en los .DBF de ContaPlus.
- Un lote con errores de validación no se genera.
- La numeración de asientos continúa la del diario y la de los lotes pendientes.
- El diseño de registro de SUENLACE.DAT debe validarse con una importación de prueba en la versión de ContaPlus del despacho antes del primer uso real.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
