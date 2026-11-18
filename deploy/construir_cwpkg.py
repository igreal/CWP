"""Empaqueta Argos como .cwpkg (zip + manifest.yaml firmado con HMAC-SHA256).

Uso:
    CWP_PACKAGE_SIGNING_KEY=... python deploy/construir_cwpkg.py [salida]

Contenido del .cwpkg:
    manifest.yaml        identidad, versión, compatibilidad, MCP, hash de cada fichero y firma
    paquete.json         especificación completa para el cargador
    paquete/**           fichas, skills, SOP, conocimiento, tareas y configuración de ejemplo
    mcp/ic/**            código de los conectores (para la instalación en el servidor)
    deploy/**            docker-compose.ic.yml y .env.ic.example

La firma cubre el manifest canónico (JSON ordenado, sin el campo «firma»), que a su
vez incluye el SHA-256 de cada fichero: alterar cualquier fichero invalida el paquete.
Si scripts/cwpkg.py del repositorio usa otro esquema, vuelve a firmar con él.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "generador"))
import spec as S  # noqa: E402

ORIGENES = {
    "paquete.json": BASE / "paquetes/argos-ic/paquete.json",
    "paquete": BASE / "paquetes/argos-ic/paquete",
    "mcp/ic": BASE / "mcp-servers/ic",
    "deploy/docker-compose.ic.yml": BASE / "deploy/docker-compose.ic.yml",
    "deploy/.env.ic.example": BASE / "deploy/.env.ic.example",
}
EXCLUIR = {"__pycache__", ".pytest_cache"}


def ficheros():
    for destino, origen in ORIGENES.items():
        if origen.is_file():
            yield destino, origen
        else:
            for p in sorted(origen.rglob("*")):
                if p.is_file() and not (set(p.parts) & EXCLUIR) and p.suffix != ".pyc":
                    yield f"{destino}/{p.relative_to(origen).as_posix()}", p


def canonico(m: dict) -> bytes:
    return json.dumps({k: v for k, v in m.items() if k != "firma"}, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode()


def construir(salida: Path) -> Path:
    lista = list(ficheros())
    manifest = {
        "formato": "cwpkg/1",
        "id": S.EMPRESA["slug"],
        "nombre": S.EMPRESA["nombre"],
        "version": S.EMPRESA["version"],
        "cwp_min": S.EMPRESA["cwp_min"],
        "tipo": "empresa",
        "descripcion": S.EMPRESA["descripcion"],
        "salida_principal": S.EMPRESA["salida_principal"],
        "creado": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "autor": "Cognition Workers",
        "contenido": {"agentes": len(S.AGENTES), "puestos": len(S.HUMANOS), "skills": len(S.SKILLS),
                      "procesos": len(S.SOPS), "tareas": len(S.TAREAS), "canales": len(S.CANALES)},
        "mcp": [{"nombre": n, "puerto": p, "url": f"http://{n}:{p}/sse", "imagen": "cwp-mcp-ic:1.0.0",
                 "tools": len(t)} for n, (p, _, t) in S.MCP.items()],
        "mcp_requeridos_cwp": sorted(S.MCP_CWP),
        "merge": {"estrategia": "versionada", "claves": {"agentes": "slug", "skills": "slug", "procesos": "codigo",
                                                         "tareas": "id", "canales": "nombre"},
                  "conservar_en_destino": ["listas.yaml", "vigilancia.yaml", "difusion.yaml", "agentes.enabled",
                                           "tareas.activa"]},
        "ficheros": {d: hashlib.sha256(p.read_bytes()).hexdigest() for d, p in lista},
    }
    clave = os.getenv("CWP_PACKAGE_SIGNING_KEY")
    if clave:
        manifest["firma"] = {"algoritmo": "HMAC-SHA256",
                             "valor": hmac.new(clave.encode(), canonico(manifest), hashlib.sha256).hexdigest()}
    else:
        manifest["firma"] = None
        print("aviso: sin CWP_PACKAGE_SIGNING_KEY, el paquete sale sin firmar", file=sys.stderr)
    salida.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.yaml", yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False))
        for d, p in lista:
            z.write(p, d)
    return salida


def verificar(ruta: Path, clave: str | None) -> list[str]:
    errores = []
    with zipfile.ZipFile(ruta) as z:
        m = yaml.safe_load(z.read("manifest.yaml"))
        for d, h in m["ficheros"].items():
            if hashlib.sha256(z.read(d)).hexdigest() != h:
                errores.append(f"hash distinto: {d}")
        extra = set(z.namelist()) - set(m["ficheros"]) - {"manifest.yaml"}
        errores += [f"fichero no declarado: {x}" for x in sorted(extra)]
        if clave:
            if not m.get("firma"):
                errores.append("paquete sin firma")
            elif not hmac.compare_digest(m["firma"]["valor"],
                                         hmac.new(clave.encode(), canonico(m), hashlib.sha256).hexdigest()):
                errores.append("firma no válida")
    return errores


if __name__ == "__main__":
    destino = Path(sys.argv[1] if len(sys.argv) > 1 else BASE / f"dist/{S.EMPRESA['slug']}-{S.EMPRESA['version']}.cwpkg")
    p = construir(destino)
    e = verificar(p, os.getenv("CWP_PACKAGE_SIGNING_KEY"))
    print(p, "OK" if not e else e, f"{p.stat().st_size // 1024} KB")
