#!/bin/bash
# Fija el prefijo de piezas de cada departamento de 2bajocero en MCP-CONTENIDOS (idempotente)
# y enseña qué tools de contenidos tiene concedidas cada DW-01. No toca nada más.
cd "$(dirname "$0")"
set -euo pipefail
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }

MAPA=$(dc exec -T backend python - <<'PY'
from app.core.database import SessionLocal
from app.core.tenancy import system_scope
from app.models.tenant import Tenant
from app.models.department import Department
from app.models.agent import Agent
PREF = {"pymes": "PYM", "bienestar": "PAU", "buceo": "SUB", "empleo": "EPC", "ahorro": "GBC", "ia": "CGW"}
db = SessionLocal()
with system_scope():
    t = db.query(Tenant).filter(Tenant.slug == "2bajocero").first()
    if t is None:
        raise SystemExit("✘ No existe la empresa 2bajocero")
    for d in db.query(Department).filter(Department.tenant_id == t.id).all():
        if d.slug in PREF:
            print(f"DEPT {d.slug} {d.id} {PREF[d.slug]}")
        for a in db.query(Agent).filter(Agent.tenant_id == t.id, Agent.department_id == d.id,
                                        Agent.slug.like("dw-01%")).all():
            tools = sorted(g.mcp_tool.name for g in a.mcp_tool_grants or []
                           if g.mcp_tool and g.mcp_tool.server and g.mcp_tool.server.slug == "mcp-contenidos")
            print(f"INFO {d.slug} · {a.slug}: {', '.join(tools) or '(ninguna tool de contenidos)'}")
db.close()
PY
)
echo "$MAPA" | sed -n 's/^INFO /  /p'
echo
echo "$MAPA" | grep '^DEPT ' | while read -r _ slug id pref; do
  dc exec -T -e DEPT="$id" -e PREF="$pref" mcp-contenidos python -c '
import os, sys; sys.path.insert(0, ".")
from shared import contenidos as C
try:
    print("  ✔", C.configurar("2bajocero", os.environ["DEPT"], os.environ["PREF"], "instalacion"))
except Exception as e:
    print("  ✘", e)
' </dev/null | sed "s/^/$slug /"
done
echo
echo "Listo. Pide a DW-01 que cree las piezas: el código ya sale solo (PYM-AAAA-nnnn…)."
