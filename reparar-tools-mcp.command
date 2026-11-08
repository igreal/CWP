#!/bin/bash
# Repara las tools MCP de 2bajocero: une duplicadas (backlog-resumen / backlog_resumen) conservando
# los permisos de los agentes y clasifica las que estén «sin clasificar» con la clasificación del
# paquete (catálogo MCP). Primero enseña lo que haría; aplica solo si confirmas.
cd "$(dirname "$0")"
set -euo pipefail
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }

py() {
dc exec -T -e APLICAR="$1" backend python - <<'PY'
import os
from collections import defaultdict
from app.core.database import SessionLocal
from app.core.tenancy import system_scope
from app.models.tenant import Tenant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.agent import Agent, AgentMcpToolGrant
from app.models.package import McpCatalogEntry

aplicar = os.environ["APLICAR"] == "1"
db = SessionLocal()
cambios = 0
with system_scope():
    t = db.query(Tenant).filter(Tenant.slug == "2bajocero").first()
    if t is None:
        raise SystemExit("✘ No existe la empresa 2bajocero")
    catalogo = {e.slug: {x.get("name"): (x.get("governance") or "") for x in (e.tools or [])}
                for e in db.query(McpCatalogEntry).all()}
    for s in db.query(McpServer).filter(McpServer.tenant_id == t.id).order_by(McpServer.slug).all():
        grupos = defaultdict(list)
        for tool in db.query(McpTool).filter(McpTool.server_id == s.id).all():
            grupos[tool.name].append(tool)
        for nombre, filas in sorted(grupos.items()):
            filas.sort(key=lambda x: (x.slug != nombre, not x.governance))
            keep = filas[0]
            gov = keep.governance or next((x.governance for x in filas if x.governance), "") \
                or catalogo.get(s.slug, {}).get(nombre, "")
            for otra in filas[1:]:
                for g in db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.mcp_tool_id == otra.id).all():
                    if not db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == g.agent_id,
                                                              AgentMcpToolGrant.mcp_tool_id == keep.id).first():
                        db.add(AgentMcpToolGrant(tenant_id=t.id, agent_id=g.agent_id, mcp_tool_id=keep.id))
                    db.delete(g)
                db.flush()
                db.delete(otra)
                print(f"  {s.slug} · {nombre}: duplicada «{otra.slug}» unida a «{keep.slug}»")
                cambios += 1
            if not keep.governance and gov:
                keep.governance = gov
                print(f"  {s.slug} · {nombre}: sin clasificar → {gov}")
                cambios += 1
            elif not gov:
                print(f"  {s.slug} · {nombre}: sigue SIN clasificar (no está en el paquete)")
        db.flush()
    # Quién tiene concedida backlog_resumen, por departamento
    tool = (db.query(McpTool).join(McpServer, McpServer.id == McpTool.server_id)
            .filter(McpServer.tenant_id == t.id, McpServer.slug == "mcp-contenidos", McpTool.name == "backlog_resumen").first())
    if tool is not None:
        n = db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.mcp_tool_id == tool.id).count()
        print(f"\nbacklog_resumen: gobierno «{tool.governance or 'sin clasificar'}», concedida a {n} agentes "
              f"(el paquete la da a DW-00, DW-01 y DW-02 de cada departamento: 18)")
    if aplicar:
        db.commit(); print(f"\n✔ Aplicados {cambios} cambios")
    else:
        db.rollback(); print(f"\n{cambios} cambios pendientes (no aplicados)")
db.close()
PY
}

echo "== Qué haría"
py 0
read -r -p "¿Aplicar? [s/N] " R
[ "$R" = s ] || { echo "Sin cambios."; exit 0; }
py 1
echo "Listo. Si algún agente no tiene backlog_resumen, ejecuta ./instalar-2bajocero.command y elige «s»."
