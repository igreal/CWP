"""Indexa las fuentes locales de una empresa (o de todas) en su conocimiento.

  python scripts/indexar_fuentes.py                 # todas las carpetas datos/fuentes/<slug>
  python scripts/indexar_fuentes.py --empresa aliseda-it
  python scripts/indexar_fuentes.py --empresa aliseda-it --desde /ruta/al/directorio

Con ``--desde`` se copia el directorio entero (con subcarpetas) dentro de
``fuentes/<empresa>/<nombre-del-directorio>`` antes de indexar.

La carpeta local ``datos/fuentes/<slug-empresa>/`` se vuelca a texto en el área
«fuentes» del conocimiento y el área «aprendizajes» (de los agentes) se exporta
de vuelta a ``_aprendizajes/``. El worker lo repite solo cada FUENTES_SYNC_EVERY_S.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--empresa", help="slug de la empresa (por defecto, todas las carpetas presentes)")
    ap.add_argument("--desde", help="directorio local a volcar en fuentes/<empresa>/ antes de indexar")
    args = ap.parse_args()

    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope, tenant_scope
    from app.models.tenant import Tenant
    from app.services import fuentes_index

    root = fuentes_index.fuentes_root()
    if not root.is_dir():
        sys.exit(f"No existe la carpeta de fuentes: {root}")

    if args.desde:
        import shutil

        if not args.empresa:
            sys.exit("--desde necesita --empresa <slug>")
        origen = Path(args.desde).expanduser()
        if not origen.is_dir():
            sys.exit(f"No existe el directorio: {origen}")
        destino = root / args.empresa.strip().lower() / origen.name
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copytree(origen, destino, dirs_exist_ok=True)
        print(f"· copiado {origen} → {destino}")

    with system_scope():
        db = SessionLocal()
        try:
            if args.empresa:
                slugs = {args.empresa.strip().lower(): None}
            else:
                slugs = {p.name: None for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))}
            tenants = {t.slug: str(t.id) for t in db.query(Tenant).all()}
        finally:
            db.close()

    for slug in sorted(slugs):
        tid = tenants.get(slug)
        if not tid:
            print(f"· {slug}: sin empresa con ese slug — carpeta ignorada")
            continue
        with tenant_scope(tid):
            db = SessionLocal()
            try:
                res = fuentes_index.sync_tenant(db, tid, slug)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                print(f"✖ {slug}: {exc}")
                continue
            finally:
                db.close()
        print(f"✔ {slug}: {res['nuevos']} nuevos, {res['actualizados']} actualizados, "
              f"{res['borrados']} borrados, {res['sin_cambio']} sin cambio, "
              f"{res['no_legibles']} no legibles, {res['exportados']} exportados a _aprendizajes")


if __name__ == "__main__":
    main()
