# Kit de carga de Subacuático.com en CWP

Limpia la organización y los agentes actuales de CWP y carga la arquitectura completa de Subacuático.com: 1 organización, 6 roles humanos, 18 agentes con su *system prompt* compilado, 57 skills, 20 MCP con permisos por agente, 29 documentos de conocimiento troceados para RAG, 17 suscripciones de eventos, 20 tipos de pieza y 15 tareas programadas.

Todo ocurre en **una sola transacción**: si algo falla, CWP queda exactamente como estaba. Antes de tocar nada se hace una copia de seguridad restaurable.

## Contenido

| Fichero | Para qué |
|---|---|
| `cwp_load.py` | El script |
| `paquete/` | Los .md de Subacuático.com (fuente de verdad) |
| `config.example.yaml` | Conexión, personas por rol, modelos, endpoints de MCP, autonomía |
| `mapping.yaml` | Qué tabla/columna de CWP recibe cada entidad y qué se limpia |
| `schema.sql` | Esquema de referencia `cwp.*` (se crea solo si faltan las tablas) |
| `triggers.yaml` | Tareas programadas de los agentes |

## Pasos (en el ZGX)

```bash
cd cwp-subacuatico-loader
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml         # editar: dsn, humanos, modelos.llm, mcp_endpoints
```

1. **Ver las tablas reales de CWP** y ajustar `mapping.yaml` si no coinciden con el esquema de referencia:
   ```bash
   python cwp_load.py introspect
   ```
   Si CWP guarda agentes, skills, etc. en otras tablas o con otros nombres de columna, cámbialos en `mapping.yaml` (`table` y `columns`). Si existen tablas de ejecución que referencian agentes (tareas, mensajes, ejecuciones), añádelas a `wipe.extra_tables`: el script lo detecta y se niega a empezar si falta alguna.
2. **Simular** (no modifica nada):
   ```bash
   python cwp_load.py plan
   ```
3. **Ensayo real** (hace todo y revierte al final):
   ```bash
   python cwp_load.py apply --ensayo
   ```
4. **Aplicar** (copia de seguridad + limpieza + carga + verificación). Pide escribir `ORG-SUBACUATICO` para confirmar:
   ```bash
   python cwp_load.py apply
   ```
5. **Comprobar la preparación para arrancar**:
   ```bash
   python cwp_load.py check --actualizar-estado
   ```
   Revisa PostgreSQL, pgvector, Ollama y el modelo, ComfyUI, cada MCP y cada humano, y dice **qué agentes pueden arrancar ya y qué les falta**.

Para volver atrás: `python cwp_load.py restore --fichero backups/cwp-AAAAMMDD-HHMMSS.json`.

## Qué queda cargado

- Los agentes en **N0 (sombra)** y **detenidos**; tú los levantas. Si quieres saltarte la fase de sombra, `autonomia.forzar_nivel` (nunca supera el máximo de cada agente). No lo recomiendo hasta pasar las puertas de `07-implantacion/01-hoja-de-ruta.md`.
- Las tareas programadas, **desactivadas** (`activar_triggers: true` para activarlas).
- Cada *system prompt* incluye sus guardarraíles específicos, las líneas rojas y el escalado de la organización, y la lista de prácticas de buceo prohibidas (`compilar_prompts: true`). Así funciona aunque CWP no inyecte todavía los guardarraíles globales.
- Los MCP con endpoint en `config.yaml` quedan `configurado` y pasan a `activo` tras `check`; el resto, `pendiente`.

## Variables de entorno

`CWP_DSN` sustituye a `base_datos.dsn`.

## Requisitos

Python 3.10+, `psycopg` 3 y `PyYAML`. `pg_dump` es opcional (la copia JSON se hace siempre). pgvector es opcional (sin él, los embeddings se guardan como JSON).

## Notas relacionadas
- [[cwp-5.0]]
- [[plan-2bajocero]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[03-checklist-importacion]]
