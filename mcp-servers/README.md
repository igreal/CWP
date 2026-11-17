# CWP · servidores MCP

Conectores [Model Context Protocol](https://modelcontextprotocol.io) (transporte **SSE**) que los Digital Workers de CWP usan como herramientas. Cada tool se clasifica en la consola (lectura / escritura interna / efecto externo) antes de ofrecerse a un agente.

| Servidor | Puerto | Tools |
|----------|--------|-------|
| **Utils** | 8105 | `excel_metadatos`, `excel_rango`, `excel_validar`, `excel_escribir`, `tabla_limpiar`, `fs_listar`, `fs_depositar`, `fs_recoger`, `fs_sanear_nombre`, `fs_renombrar` |
| **Gmail** | 8110 | `gmail_buscar`, `gmail_leer`, `gmail_hilo`, `gmail_etiquetas`, `gmail_adjunto`, `gmail_estado` · efecto externo: `gmail_crear_borrador`, `gmail_etiquetar`, `gmail_enviar` |
| **Sheets** | 8111 | `sheets_buscar`, `sheets_metadatos`, `sheets_leer`, `sheets_consultar` · efecto externo: `sheets_anexar_fila`, `sheets_actualizar_fila`, `sheets_escribir_rango`, `sheets_crear` |
| **Docs** | 8112 | `docs_buscar`, `docs_leer`, `docs_exportar_pdf` · efecto externo: `docs_crear`, `docs_desde_plantilla`, `docs_anexar` |
| **ContaPlus** | 8113 | `contaplus_empresas`, `contaplus_subcuentas`, `contaplus_saldos`, `contaplus_mayor`, `contaplus_buscar_apuntes`, `contaplus_deudores`, `contaplus_validar_asientos`, `contaplus_lotes` · efecto externo: `contaplus_preparar_enlace` |

| **WordPress** · **YouTube** · **Instagram** · **TikTok** · **Analítica** · **Afiliados** · **Medios** · **Investigación** | 8120-8127 | Conectores de Subacuático: ver [`../docs/subacuatico.md`](../docs/subacuatico.md) |

Google (Gmail, Sheets, Docs): OAuth de usuario. `credentials.json` (cliente «Aplicación de escritorio») en `datos/google/`, luego `./cwp-mac.sh google-autorizar` (crea `token.json`) y `./cwp-mac.sh google-preparar [--demo]` (crea el registro maestro, las carpetas y las plantillas y guarda sus alias en `recursos.json`). Sin token, las tools responden un error claro y CWP puede descubrirlas igualmente.

ContaPlus: lee `SUBCTA.DBF` y `DIARIO.DBF` de cada empresa en `datos/contaplus/empresas/<código>/` y escribe lotes de asientos (`SUENLACE.DAT` + `LEEME.txt` + `lote.json`) en `datos/contaplus/enlace/<código>/pendientes/` para importarlos desde ContaPlus. Nunca modifica los .DBF. `./cwp-mac.sh contaplus-demo` genera tres empresas de demostración.

Estos cuatro servicios están en el `docker-compose.yml` principal (el backend los alcanza por nombre de servicio); los registra el paquete `paquetes/fincas`.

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

## Notas relacionadas
- [[plataforma-saas]]
- [[paquetes/fincas/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
