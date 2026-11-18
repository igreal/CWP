#!/bin/bash
# 2bajocero en MCP-CONTENIDOS:
#  1) series, piezas, cuentas, publicaciones y registros guardados con el slug del departamento
#     («buceo») pasan al id del departamento, que es lo que filtra el MCP;
#  2) fija los 6 prefijos (idempotente);
#  3) dice si la empresa tiene Google conectado (lo que usan YouTube, Gmail, Docs…).
# Antes copia la BD a datos/contenidos/2bajocero/contenidos.db.bak-<fecha>.
cd "$(dirname "$0")"
set -euo pipefail
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }

MAPA=$(dc exec -T backend python - </dev/null 2>/dev/null <<'PY'
import json
from app.core.database import SessionLocal
from app.core.tenancy import system_scope
from app.models.tenant import Tenant, TenantIntegration
from app.models.department import Department
db = SessionLocal()
with system_scope():
    t = db.query(Tenant).filter(Tenant.slug == "2bajocero").one()
    deps = {d.slug: str(d.id) for d in db.query(Department).filter(Department.tenant_id == t.id).all()}
    g = db.query(TenantIntegration).filter(TenantIntegration.tenant_id == t.id, TenantIntegration.provider == "google").first()
    google = f"{g.status} · {g.account or 'sin cuenta'}" if g else "NO conectado"
print(json.dumps({"deps": deps, "google": google}))
db.close()
PY
)
[ -n "$MAPA" ] || { echo "✘ No pude leer los departamentos de 2bajocero"; exit 1; }
echo "Google en 2bajocero: $(echo "$MAPA" | python3 -c 'import json,sys; print(json.load(sys.stdin)["google"])')"

cp datos/contenidos/2bajocero/contenidos.db "datos/contenidos/2bajocero/contenidos.db.bak-$(date +%Y%m%d-%H%M%S)"
dc exec -T -e MAPA="$MAPA" mcp-contenidos python - </dev/null <<'PY'
import json, os, sqlite3, sys
sys.path.insert(0, ".")
from shared import contenidos as C
deps = json.loads(os.environ["MAPA"])["deps"]
PREF = {"pymes": "PYM", "bienestar": "PAU", "buceo": "SUB", "empleo": "EPC", "ahorro": "GBC", "ia": "CGW"}
ruta = os.path.join(os.getenv("CONTENIDOS_DIR", "/data/contenidos"), "2bajocero", "contenidos.db")
C.estado_contenidos("2bajocero", "-")          # abre la BD y aplica las migraciones pendientes
db = sqlite3.connect(ruta)
db.execute("PRAGMA foreign_keys = OFF")        # piezas/publicaciones referencian (id, vertical)
with db:
    for slug, did in deps.items():
        for tabla in ("series", "piezas", "cuentas", "publicaciones", "registros"):
            n = db.execute(f"UPDATE {tabla} SET vertical=? WHERE vertical=?", (did, slug)).rowcount
            if n:
                print(f"  {tabla}: {n} de «{slug}» → departamento {slug}")
db.execute("PRAGMA foreign_keys = ON")
malos = db.execute("PRAGMA foreign_key_check").fetchall()
print("  integridad:", "OK" if not malos else malos)
db.close()
for slug, did in deps.items():
    if slug in PREF:
        try:
            print(f"  prefijo {slug}: {C.configurar('2bajocero', did, PREF[slug], 'instalacion')['prefijo']}")
        except Exception as e:
            print(f"  prefijo {slug}: ✘ {e}")
for slug, did in sorted(deps.items()):
    e = C.estado_contenidos("2bajocero", did)
    piezas = sum(e["conteos"].values())
    print(f"  {slug:<10} prefijo {e['prefijo'] or '—':<4} piezas {piezas:<3} cuentas {e['cuentas']}")
PY
echo "Listo."
