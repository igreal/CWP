#!/bin/bash
set -e

echo "Preparando base de datos..."
python scripts/ensure_database.py

echo "Ejecutando migraciones Alembic..."
python -m alembic upgrade head

echo "Sincronizando catálogo de permisos y roles..."
python -c "
import asyncio
from app.core.init_db import init_db
asyncio.run(init_db())
"

# En production no se siembra ni sincroniza catálogo demo salvo petición explícita (=1).
# Fuera de production el default sigue siendo ejecutar cada bloque.
_seed_enabled() {
  local explicit="$1"
  if [ "${ENVIRONMENT}" = "production" ]; then
    [ "$explicit" = "1" ]
  else
    [ "${explicit:-1}" = "1" ]
  fi
}

# En production los scripts opcionales son bloqueantes; en dev se tolera fallo (|| true).
_run_startup_script() {
  local script_path="$1"
  if [ "${ENVIRONMENT}" = "production" ]; then
    python "$script_path"
  else
    python "$script_path" || true
  fi
}

# Después de alembic y ANTES de los seeds: sync_consulta_activos.py hace
# knowledge_docs.clear() y la migración salta a los agentes sin documentos.
# Si se invierte el orden, el conocimiento se pierde en silencio.
if [ -f scripts/migrate_knowledge_to_blob.py ]; then
  echo "Migrando conocimiento histórico a áreas + Blob..."
  _run_startup_script scripts/migrate_knowledge_to_blob.py
fi

if _seed_enabled "${KIRIL_SEED_DEMO_USERS:-}" && [ -f scripts/seed_kiril_demo.py ]; then
  echo "Sembrando usuarios demo..."
  _run_startup_script scripts/seed_kiril_demo.py
fi

if _seed_enabled "${KIRIL_SEED_CONSULTA_ACTIVOS:-${KIRIL_SEED_NPL_PLATFORM:-}}" && [ -f scripts/seed_consulta_activos.py ]; then
  echo "Sembrando agente de consulta de activos..."
  _run_startup_script scripts/seed_consulta_activos.py
fi

if _seed_enabled "${KIRIL_SEED_CICLO_ENSAYO:-}" && [ -f scripts/seed_ciclo_ensayo.py ]; then
  echo "Sembrando agente de ensayo del motor de ciclos..."
  _run_startup_script scripts/seed_ciclo_ensayo.py
fi

if [ -f scripts/clean_inbox_demo_fixtures.py ]; then
  echo "Eliminando fixtures demo del inbox (si existen)..."
  _run_startup_script scripts/clean_inbox_demo_fixtures.py
fi

if _seed_enabled "${KIRIL_SYNC_MCP_LOCAL:-}" && [ -f scripts/sync_mcp_local.py ]; then
  echo "Sincronizando MCP locales en catálogo Kiril..."
  _run_startup_script scripts/sync_mcp_local.py
fi

if _seed_enabled "${KIRIL_SYNC_CONSULTA_ACTIVOS:-${KIRIL_SYNC_NPL_PLATFORM:-}}" && [ -f scripts/sync_consulta_activos.py ]; then
  echo "Sincronizando skills/knowledge de consulta de activos..."
  _run_startup_script scripts/sync_consulta_activos.py
fi

echo "Iniciando API..."
if [ "${KIRIL_DEV_RELOAD:-0}" = "1" ]; then
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
else
  exec gunicorn app.main:app --bind 0.0.0.0:8000 --worker-class uvicorn.workers.UvicornWorker --workers "${WEB_CONCURRENCY:-2}" --timeout 330 --access-logfile -
fi
