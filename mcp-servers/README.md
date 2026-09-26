# CWP · servidores MCP

Conectores [Model Context Protocol](https://modelcontextprotocol.io) (transporte **SSE**) que los Digital Workers de CWP usan como herramientas. Cada tool se clasifica en la consola (lectura / escritura interna / efecto externo) antes de ofrecerse a un agente.

| Servidor | Puerto | Tools |
|----------|--------|-------|
| **Utils** | 8105 | `excel_metadatos`, `excel_rango`, `excel_validar`, `excel_escribir`, `tabla_limpiar`, `fs_listar`, `fs_depositar`, `fs_recoger`, `fs_sanear_nombre`, `fs_renombrar` |

## Arranque

```bash
cd mcp-servers
cp .env.example .env
docker compose up --build -d
```

Registro en CWP: **Conectores MCP → Nuevo servidor** con host `host.docker.internal`, puerto `8105`, ruta `/sse`, sin TLS. Después, **Descubrir tools** y clasifícalas.

Un servidor nuevo es un fichero en `servers/` con `FastMCP` y su servicio en `docker-compose.yml`.

## Tests

```bash
pip install -r requirements.txt
python -m pytest tests -q
```
