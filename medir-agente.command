#!/bin/bash
# Mide (solo lectura) lo que hace la consola al abrir y guardar la ficha de un agente:
# tiempo y nº de consultas SQL por paso. El guardado se ensaya y se deshace.
cd "$(dirname "$0")"
AGENTE=${1:-dw-01-director-creativo}; DEPTO=${2:-pymes}
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
dc exec -T -e AGENTE="$AGENTE" -e DEPTO="$DEPTO" backend python - <<'PY' 2>&1 | tee medicion-agente.txt
import os, time
from collections import Counter
from sqlalchemy import event, text
from sqlalchemy.orm import Session
from app.core.database import engine
from app.core.tenancy import system_scope, tenant_scope
from app.models.tenant import Tenant
from app.models.department import Department
from app.models.user import User

stats = {"n": 0, "t": 0.0}
lentas = Counter()
@event.listens_for(engine, "before_cursor_execute")
def _b(conn, cur, stmt, params, ctx, many):
    conn.info.setdefault("t0", []).append(time.perf_counter())
@event.listens_for(engine, "after_cursor_execute")
def _a(conn, cur, stmt, params, ctx, many):
    dt = time.perf_counter() - conn.info["t0"].pop()
    stats["n"] += 1; stats["t"] += dt
    lentas[" ".join(stmt.split())[:110]] += dt

def paso(nombre, fn):
    n0, t0, w0 = stats["n"], stats["t"], time.perf_counter()
    r = fn()
    print(f"{nombre:<38} {time.perf_counter()-w0:7.2f} s · {stats['n']-n0:5d} consultas · SQL {stats['t']-t0:6.2f} s")
    return r

conn = engine.connect(); outer = conn.begin()
db = Session(bind=conn, join_transaction_mode="create_savepoint")
with system_scope():
    t = db.query(Tenant).filter(Tenant.slug == "2bajocero").one()
    d = db.query(Department).filter(Department.tenant_id == t.id, Department.slug == os.environ["DEPTO"]).one()
    u = db.query(User).filter(User.is_superadmin.is_(True)).first()
    tamanos = {tb: db.execute(text(f"select count(*) from {tb}")).scalar() for tb in
               ("agents", "mcp_tools", "agent_mcp_tool_grants", "skills", "knowledge_docs", "knowledge_areas", "audit_events")
               if db.execute(text("select to_regclass(:t)"), {"t": tb}).scalar()}
print("Tamaño (todas las empresas):", tamanos)
with tenant_scope(str(t.id), str(d.id)):
    from app.services import agent_catalog_service as A
    from app.services import platform_catalog_service as catalog
    from app.services.mcp_catalog_service import list_mcp_servers_out
    from app.services.knowledge_area_service import list_areas
    from app.api.platform import _agent_brief
    print(f"\n== Abrir la ficha de {os.environ['AGENTE']} ({os.environ['DEPTO']})")
    paso("GET /platform/agents (lista)", lambda: [_agent_brief(a) for a in A.list_agents(db)])
    ag = paso("get_agent", lambda: A.get_agent(db, os.environ["AGENTE"]))
    out = paso("agent_to_out (respuesta de la ficha)", lambda: A.agent_to_out(ag, A.list_all_mcp_servers(db), db=db))
    paso("GET /platform/mcp-servers", lambda: list_mcp_servers_out(db))
    paso("GET /platform/skills", lambda: [catalog.skill_to_brief(s) for s in catalog.list_skills(db)])
    paso("GET /knowledge/areas", lambda: list_areas(db))
    print(f"\n== Guardar sin cambios (PATCH, ensayado y deshecho)")
    payload = {
        "mission": ag.mission, "skill_slugs": out.skill_slugs,
        "mcp_grants": [{"mcp_slug": g.mcp_slug, "access_level": g.access_level,
                        "tool_ids": [str(x.id) for x in g.tools if x.allowed]} for g in out.mcp_grants],
        "knowledge_grants": out.knowledge_grants,
    }
    ag2 = paso("update_agent", lambda: A.update_agent(db, ag, payload))
    paso("agent_to_out tras guardar", lambda: A.agent_to_out(ag2, A.list_all_mcp_servers(db), db=db))
print("\nConsultas más costosas (tiempo acumulado):")
for q, s in lentas.most_common(8):
    print(f"  {s:6.2f} s  {q}")
db.close(); outer.rollback(); conn.close()
PY
echo "(guardado en medicion-agente.txt)"
