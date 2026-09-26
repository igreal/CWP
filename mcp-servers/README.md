# MCP Aliseda · servidores externos

Seis servidores [Model Context Protocol](https://modelcontextprotocol.io) (transporte **SSE**): cuatro de consulta **parametrizada y de solo lectura** sobre las bases SQL Server de Aliseda (activos, cartera, judicial, ocupación), uno de negocio VAyS (`sareb`) y uno transversal (`utils`) de Excel y filesystem.

## Arquitectura

| Servidor | Puerto | Base(s) SQL | Tools |
|----------|--------|-------------|-------|
| **Activos** | 8101 | `ALS_NEWMMT` | `get_ficha_activo` |
| **Prinex** | 8102 | `ANT_ANPRPROPDB`, `ALSPX` | `get_cartera_activo`, `list_estados_activo` |
| **Judicial / SAE** | 8103 | `alssae-SAE_ALISEDA` | `list_expedientes_sae`, `get_expediente_sae` |
| **Ocupación / GDP** | 8104 | `ALS_GDP` | `get_posesion`, `list_informes_ocupacionales`, `list_ocupantes` |
| **Utils** | 8105 | — (Excel + FS) | `excel_metadatos`, `excel_rango`, `excel_validar`, `excel_escribir`, `tabla_limpiar`, `fs_listar`, `fs_depositar`, `fs_recoger`, `fs_sanear_nombre`, `fs_renombrar` |
| **SAREB / DE-VAYS** | 8106 | `ALSPM_OTHERS` | `query_bucket_vays`, `muestra_bucket_vays`, `resumen_bucket_vays`, `generar_anexo1_prueba`, `datos_basicos_inmueble` |

Kiril registra estos conectores en su catálogo y el agente que tenga concesión los invoca cuando `MCP_LIVE_ENABLED=true`.

```
Usuario → Kiril Inbox → agent_chat_engine → MCP (SSE) → SQL Server
```

## Requisitos

1. Instancia **SQL Server** con las bases de consulta restauradas y accesible desde los contenedores MCP.
2. ODBC Driver 18 for SQL Server (en imagen Docker o host).
3. Variables en `mcp-servers/.env` (host, usuario, contraseña, nombres de base).

## Arranque rápido

```bash
cd mcp-servers
copy .env.example .env
# Editar MSSQL_HOST, MSSQL_PASSWORD y bases si difieren del entorno
docker compose up --build -d

cd ../kiril
# En .env: MCP_LIVE_ENABLED=true
docker compose exec backend python scripts/sync_mcp_local.py
docker compose restart backend
```

Endpoints SSE:

- http://127.0.0.1:8101/sse — Activos  
- http://127.0.0.1:8102/sse — Prinex  
- http://127.0.0.1:8103/sse — Judicial  
- http://127.0.0.1:8104/sse — Ocupación  
- http://127.0.0.1:8105/sse — Utils (Excel + filesystem)  
- http://127.0.0.1:8106/sse — SAREB / DE-VAYS 

## Probar un tool (host)

```bash
cd mcp-servers
pip install -r requirements.txt
set MSSQL_HOST=<host-sql>
python servers/activos_server.py
```

## Integración Kiril

| Variable | Descripción |
|----------|-------------|
| `MCP_LIVE_ENABLED` | `true` → inbox usa tools reales; `false` → LLM sin datos MCP |
| `MCP_DEFAULT_HOST` | Host visto desde el contenedor backend (`host.docker.internal` en Docker Desktop) |

Tras `sync_mcp_local.py`, la consola **Conectores MCP** muestra los servidores registrados.

## Consultas y esquema

Las queries están en `shared/queries/`. Referencia de tablas/columnas: `docs/schema-map.json`.

- **PII**: enmascarado en servidor antes de devolver JSON.
- Si una base no está disponible, la tool devuelve `{"error": "Base [X] no disponible..."}`.
- **SAREB / fixtures**: `resumen_bucket_vays` (lectura, solo agregados sobre BALANCE+TSCD; el recuento de contrato es un `COUNT` aparte) para ver buckets y cobertura PRINEX; `muestra_bucket_vays` elige IDs en una query ligera (`ORDER BY NEWID()` o `ID_SAREB`) y rellena el detalle con el JOIN canónico de `query_bucket_vays`. Filtrable (`bucket`, `con_prinex`, `reservado`). `generar_anexo1_prueba` fabrica un Anexo1 marcado como PRUEBA (`es_prueba`, A1 de aviso, nombre `PRUEBA_Anexo1_…`). `DES_SERVICER_COMERCIAL` y `ESTRATEGIA` del xlsx sintético son inventadas para rellenar el formato.

## Scripts de validación (opcional)

```bash
python scripts/list_dbs.py
python scripts/validate_poc_coverage.py   # smoke test de queries
python scripts/validate_sae_judicial.py   # SAE + match Prinex
```
