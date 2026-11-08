#!/bin/bash
# Instala (actualiza) el paquete 2bajocero en PRE desde la línea de comandos, igual que
# Plataforma → Paquetes .cwpkg: sube la versión, enseña la vista previa y pide confirmación.
cd "$(dirname "$0")"
set -euo pipefail
PKG=paquetes-cwpkg/dist/2bajocero-0.4.0.cwpkg
INSTALADOR=igreal@gmail.com
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
[ -f "$PKG" ] || { echo "✘ No existe $PKG"; exit 1; }
dc cp "$PKG" backend:/tmp/paquete.cwpkg

py() {  # py <modo> <sobrescribir> [release_id]
dc exec -T -e MODO="$1" -e SOBRE="$2" -e RID="${3:-}" -e INSTALADOR="$INSTALADOR" backend python - <<'PY'
import json, os, sys
from collections import Counter
from app.core.database import SessionLocal
from app.services.cwpkg import service as P

db = SessionLocal()
sobre = os.environ["SOBRE"] == "1"
try:
    if os.environ["MODO"] == "previa":
        r, avisos, nuevo = P.upload_release(db, open("/tmp/paquete.cwpkg", "rb").read(), filename="2bajocero-0.4.0.cwpkg")
        db.commit()
        print(f"RELEASE={r.id}")
        v = P.preview(db, str(r.id), overwrite=sobre)
        print(f"Paquete {v['paquete'].get('package_id')} {v['paquete'].get('version')} → empresa {v['empresa']} "
              f"(instalada: {v.get('version_instalada')}) · sobrescribir={sobre}")
        print("Resumen:", json.dumps(v["resumen"], ensure_ascii=False))
        acciones = Counter((e.get("accion") or e.get("action") or e.get("estado") or "?") for e in v["elementos"] if isinstance(e, dict))
        print("Elementos por acción:", dict(acciones))
        conflictos = [e for e in v["elementos"] if isinstance(e, dict) and "conflict" in json.dumps(e, ensure_ascii=False).lower()]
        for e in conflictos[:40]:
            print("  conflicto:", json.dumps(e, ensure_ascii=False)[:200])
        print(f"Avisos: {len(v['avisos'])}")
    else:
        res = P.install(db, os.environ["RID"], overwrite=sobre, installer_email=os.environ["INSTALADOR"])
        print("Instalado:", json.dumps(res["instalacion"], ensure_ascii=False, default=str)[:600])
        print("Documentos escritos:", res.get("documentos_escritos"))
        for c in res.get("conectores") or []:
            print("  ", c)
except Exception as exc:
    db.rollback()
    print("✘", type(exc).__name__, exc)
    sys.exit(1)
finally:
    db.close()
PY
}

echo "== Vista previa (fusión, sin sobrescribir cambios locales)"
SALIDA=$(py previa 0); echo "$SALIDA" | grep -v '^RELEASE='
RID=$(echo "$SALIDA" | sed -n 's/^RELEASE=//p')
echo
echo "¿Cómo instalo?  [f] fusionar (respeta lo editado en la consola)  [s] sobrescribir (deja todo como en el paquete)  [n] cancelar"
read -r -p "> " R
case "$R" in
  f|F) SOBRE=0 ;;
  s|S) echo; echo "== Vista previa con sobrescritura"; py previa 1 | grep -v '^RELEASE='; read -r -p "¿Instalar sobrescribiendo? [s/N] " C; [ "$C" = s ] || exit 0; SOBRE=1 ;;
  *) echo "Cancelado."; exit 0 ;;
esac
echo; echo "== Instalando…"
py instalar "$SOBRE" "$RID"
echo; echo "Listo. Recarga la consola (Cmd+Mayús+R)."
