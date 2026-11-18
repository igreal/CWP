#!/usr/bin/env python3
"""Herramienta de Cognition Workers para fabricar paquetes .cwpkg (CWP 5.0).

  python scripts/cwpkg.py nuevo <carpeta> --id cw.gestoria --nombre "Gestoría" --empresa gestoria-demo
        Crea el esqueleto de un paquete (manifest.yaml, marca/, conocimiento/, departamentos/).

  python scripts/cwpkg.py desde-kit <kit> <carpeta> --id cw.fincas --version 1.0.0 \\
        --empresa fincas-pisuerga --nombre-empresa "Fincas Pisuerga" --depto administracion
        Convierte un kit de organización (paquetes/<kit>) en un paquete de una empresa con un
        departamento. Repite --depto/--kit-extra para añadir más departamentos.

  python scripts/cwpkg.py construir <carpeta> <salida.cwpkg> [--firmar]
        Valida y empaqueta. Con --firmar usa CWP_PACKAGE_SIGNING_KEY (HMAC-SHA256).

  python scripts/cwpkg.py verificar <fichero.cwpkg>
        Abre el paquete, comprueba la firma y lee todos los departamentos (sin tocar ninguna BD).
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.cwpkg.archive import FORMAT, PackageError, build_package, open_package  # noqa: E402


def _manifest(pkg_id: str, name: str, version: str, company: str | None, company_name: str | None,
              depts: list[dict], logo: str | None = None, color: str | None = None) -> dict:
    m = {
        "formato": FORMAT,
        "paquete": {"id": pkg_id, "nombre": name, "version": version, "tipo": "empresa",
                    "proveedor": "Cognition Workers", "descripcion": f"Empresa virtual «{name}» para CWP 5.0"},
        "empresa": {"slug": company, "nombre": company_name or name, "logo": logo, "color": color},
        "departamentos": depts,
        "conocimiento_general": "conocimiento",
    }
    return m


def cmd_nuevo(a) -> int:
    dest = Path(a.carpeta)
    if dest.exists() and any(dest.iterdir()):
        print(f"✖ {dest} no está vacía", file=sys.stderr)
        return 1
    (dest / "marca").mkdir(parents=True, exist_ok=True)
    (dest / "conocimiento" / "empresa").mkdir(parents=True, exist_ok=True)
    (dest / "departamentos" / "general" / "paquete").mkdir(parents=True, exist_ok=True)
    (dest / "conocimiento" / "empresa" / "README.md").write_text(
        "# Conocimiento general\n\nPolíticas, catálogo y datos de la empresa que comparten todos los departamentos.\n",
        encoding="utf-8")
    (dest / "marca" / "logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" '
        'fill="#111"/><circle cx="46" cy="18" r="6" fill="#E53935"/></svg>\n', encoding="utf-8")
    m = _manifest(a.id, a.nombre, a.version, a.empresa, a.nombre,
                  [{"slug": "general", "nombre": "General", "color": "#3D5AFE", "rotulo": "GENERAL",
                    "kit": "departamentos/general"}], logo="marca/logo.svg", color="#111111")
    (dest / "manifest.yaml").write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"✔ Esqueleto creado en {dest}. Copia un kit de organización en departamentos/general/.")
    return 0


def _copy_kit(kit: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("config.yaml", "triggers.yaml"):
        if (kit / name).exists():
            shutil.copy2(kit / name, dest / name)
    shutil.copytree(kit / "paquete", dest / "paquete", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.py", ".DS_Store"))


def cmd_desde_kit(a) -> int:
    dest = Path(a.carpeta)
    kits = [Path(a.kit)] + [Path(k) for k in a.kit_extra or []]
    slugs = a.depto or []
    if len(slugs) != len(kits):
        print("✖ Indica un --depto por cada kit (el primero y cada --kit-extra)", file=sys.stderr)
        return 1
    depts = []
    for kit, slug in zip(kits, slugs):
        if not (kit / "paquete").is_dir():
            print(f"✖ {kit} no es un kit de organización (falta paquete/)", file=sys.stderr)
            return 1
        _copy_kit(kit, dest / "departamentos" / slug)
        depts.append({"slug": slug, "nombre": slug.replace("-", " ").capitalize(), "color": "#3D5AFE",
                      "rotulo": slug.upper()[:40], "kit": f"departamentos/{slug}"})
    (dest / "conocimiento").mkdir(parents=True, exist_ok=True)
    m = _manifest(a.id, a.nombre or a.nombre_empresa or a.id, a.version, a.empresa, a.nombre_empresa, depts)
    if not any((dest / "conocimiento").iterdir()):
        m.pop("conocimiento_general")
    (dest / "manifest.yaml").write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"✔ Paquete en {dest} ({len(depts)} departamento(s)). Revisa manifest.yaml (nombres, colores, logo).")
    return 0


def cmd_construir(a) -> int:
    key = os.environ.get("CWP_PACKAGE_SIGNING_KEY", "") if a.firmar else ""
    if a.firmar and not key:
        print("✖ Define CWP_PACKAGE_SIGNING_KEY para firmar", file=sys.stderr)
        return 1
    try:
        data = build_package(Path(a.carpeta), signing_key=key)
        Path(a.salida).write_bytes(data)
        a.fichero = a.salida
        rc = cmd_verificar(a)
    except PackageError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return 1
    print(f"✔ {a.salida} ({len(data) // 1024} KB{', firmado' if key else ''})")
    return rc


def cmd_verificar(a) -> int:
    from app.services.cwpkg.plan import build_company_plan

    try:
        pkg = open_package(Path(a.fichero).read_bytes(), signing_key=os.environ.get("CWP_PACKAGE_SIGNING_KEY", ""))
    except PackageError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return 1
    try:
        cp = build_company_plan(pkg)
    except PackageError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        pkg.cleanup()
        return 1
    m = pkg.manifest
    firma = "válida" if pkg.signature_valid else ("sin verificar" if pkg.signed else "sin firma")
    print(f"✔ {m.package_id} {m.version} · {m.name} · empresa {m.company_slug or '(a elegir)'} · firma {firma}")
    for k, v in cp.counts().items():
        print(f"  {k}: {v}")
    for w in cp.warnings[:30]:
        print(f"  ⚠ {w}")
    pkg.cleanup()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nuevo")
    n.add_argument("carpeta")
    n.add_argument("--id", required=True)
    n.add_argument("--nombre", required=True)
    n.add_argument("--version", default="1.0.0")
    n.add_argument("--empresa", default=None)
    k = sub.add_parser("desde-kit")
    k.add_argument("kit")
    k.add_argument("carpeta")
    k.add_argument("--id", required=True)
    k.add_argument("--version", default="1.0.0")
    k.add_argument("--nombre", default=None)
    k.add_argument("--empresa", default=None)
    k.add_argument("--nombre-empresa", default=None)
    k.add_argument("--depto", action="append")
    k.add_argument("--kit-extra", action="append")
    b = sub.add_parser("construir")
    b.add_argument("carpeta")
    b.add_argument("salida")
    b.add_argument("--firmar", action="store_true")
    v = sub.add_parser("verificar")
    v.add_argument("fichero")
    a = ap.parse_args()
    return {"nuevo": cmd_nuevo, "desde-kit": cmd_desde_kit, "construir": cmd_construir,
            "verificar": cmd_verificar}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
