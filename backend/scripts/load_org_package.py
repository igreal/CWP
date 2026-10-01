#!/usr/bin/env python3
"""Carga en CWP un paquete de organización (p. ej. Subacuático.com) usando el parser de su kit.

Se ejecuta dentro del contenedor backend (ahí están los modelos y el almacén de conocimiento):

    python scripts/load_org_package.py plan  --kit /tmp/kit
    python scripts/load_org_package.py apply --kit /tmp/kit [--ensayo] [--yes]

`--kit` es la carpeta del kit (cwp_load.py, config.yaml, triggers.yaml, paquete/).
`apply` SUSTITUYE la organización actual: organigrama, procesos, agentes (con su historial),
skills y conectores MCP (salvo `utils`). Todo en una transacción: si algo falla, no cambia nada.
Con `--ensayo` hace la carga completa y la revierte al final.
Haz antes una copia de la base de datos (el script cargar_organizacion.sh la hace por ti).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


def load_kit(kit: Path, config: str | None):
    spec = importlib.util.spec_from_file_location("cwp_load", kit / "cwp_load.py")
    if spec is None or spec.loader is None:
        sys.exit(f"No encuentro {kit / 'cwp_load.py'}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg_path = Path(config) if config else (kit / "config.yaml" if (kit / "config.yaml").exists() else kit / "config.example.yaml")
    cfg = mod.cargar_config(str(cfg_path))
    raiz = (kit / cfg.get("paquete", "paquete")).resolve() if not Path(cfg.get("paquete", "paquete")).is_absolute() else Path(cfg["paquete"])
    if not raiz.exists():
        raiz = (kit / "paquete").resolve()
    paq = mod.Paquete(raiz, cfg)
    # El kit busca triggers.yaml junto a cwp_load.py
    bundle = paq.bundle()
    errores = mod.validar_bundle(bundle)
    if errores:
        for e in errores:
            print(f"  ✖ {e}")
        sys.exit("El paquete tiene errores de coherencia; no se continúa.")
    return paq, bundle, cfg


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", choices=["plan", "apply"])
    ap.add_argument("--kit", required=True)
    ap.add_argument("--config")
    ap.add_argument("--ensayo", action="store_true", help="carga completa y revierte al final")
    ap.add_argument("--yes", action="store_true", help="no pedir confirmación")
    ap.add_argument("--empresa", help="slug de la empresa destino (por defecto, la empresa por defecto)")
    args = ap.parse_args()

    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope(args.empresa) as tid:
        _run(args, tid)


def _run(args, tenant_id: str) -> None:

    from app.core.database import SessionLocal
    from app.services import org_package_loader as L

    kit = Path(args.kit).resolve()
    paq, bundle, cfg = load_kit(kit, args.config)
    plan = L.build_plan(paq, bundle, cfg)

    print(f"\n== Paquete {plan.org_id} · {plan.org_name} ==")
    for k, v in plan.counts().items():
        print(f"  {k:<24} {v:>5}")
    for w in plan.warnings:
        print(f"  ⚠ {w}")

    db = SessionLocal()
    try:
        print("\n== Se sustituye en CWP ==")
        for k, v in L.current_counts(db).items():
            print(f"  {k:<36} {v:>5} se borran")
        extra = " y TODAS las áreas de conocimiento salvo «general»" if plan.purge_knowledge else ""
        print(f"  (se borran también las áreas de conocimiento del paquete{extra})")
        print("  (se conservan: usuarios y roles, conector utils, área de conocimiento «general», auditoría y consumo LLM)")
        if args.comando == "plan":
            print("\nNada se ha modificado.")
            return

        if not args.yes and not args.ensayo:
            resp = input(f"\nEscribe {plan.org_id} para confirmar: ").strip()
            if resp != plan.org_id:
                sys.exit("Cancelado.")

        print("\n== Limpieza + carga (una transacción) ==")
        try:
            blobs = L.wipe(db, plan)
            L.insert(db, plan)
            fallos = L.verify(db, plan)
            if fallos:
                raise RuntimeError("Verificación fallida: " + "; ".join(fallos))
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            print(f"  ✖ {exc}")
            sys.exit("Se ha revertido todo: CWP queda como estaba.")
        if args.ensayo:
            db.rollback()
            print("  ✔ Ensayo completo sin errores: transacción revertida (nada ha cambiado).")
            return
        from app.models.tenant import Tenant

        t = db.get(Tenant, tenant_id)
        if t is not None:
            t.settings = {**(t.settings or {}), "org_name": plan.org_name, "paquete": plan.org_id}
        db.commit()
        print("  ✔ Base de datos cargada y verificada")
        if plan.purged_prefixes:
            print(f"  ✔ {L.purge_files(plan)} documentos de la organización anterior eliminados del almacén")
        n = L.write_files(plan)
        print(f"  ✔ {n} documentos escritos en el almacén de conocimiento")
        for line in L.discover_tools(db, plan):
            print(f"  {line}")
        if blobs:
            from app.services.agent_catalog_service import _purge_history_blobs

            _purge_history_blobs(blobs)
            print(f"  ✔ {len(blobs)} ficheros de historial purgados")
    finally:
        db.close()

    print("\n== Siguiente paso ==")
    estado = "activos" if cfg.get("estado_agentes") == "activo" else "detenidos (desactivados en la consola)"
    print(f"  Agentes {estado}; tareas programadas guardadas en su ficha, sin ejecutar.")
    print("  Conectores MCP con endpoint: activos y con sus tools clasificadas según el paquete.")
    print("  Conectores MCP sin endpoint quedan inactivos; sus tools sin clasificar no se ofrecen (fail-closed).")
    print(f"  Recomendado: CWP_ORG_NAME={plan.org_name} en .env (nombre en el prompt de los agentes).")


if __name__ == "__main__":
    main()
