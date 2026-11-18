#!/usr/bin/env python3
"""CWP 5.0 · la aplicación vuelve a llamarse CWP (fin de la marca «Kiril» de la 4.0).

Idempotente. Cambia «Kiril» por «CWP» en código, consola, textos que leen los agentes,
paquetes de organización, scripts y documentación; restaura el logotipo y el título de CWP.

    python3 deploy/cwp_rebrand.py [--dry-run] [raíz]

No toca:
  - el dominio publicado (kiril.nostromo2122.synology.me): es un nombre del DNS y del proxy
    inverso de DSM; cambiarlo es una decisión de infraestructura (ver docs/cwp-5.0.md);
  - los parsers de kits, que siguen aceptando «Kiril» como emisor/suscriptor (paquetes 4.0);
  - este propio fichero y el histórico de git.
Los datos ya guardados en la base de datos y en el almacén de conocimiento los cambia la
migración 028_marca_cwp (y backend/scripts/marca_cwp.py para los documentos).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# Orden importa: primero las formas compuestas.
PAIRS: list[tuple[str, str]] = [
    ("CWP 5.0 (Kiril)", "CWP 5.0"),
    ("CWP 4.0 (Kiril)", "CWP 4.0"),
    ("Kiril (CWP 5.0)", "CWP 5.0"),
    ("Kiril (CWP 4.0)", "CWP 4.0"),
    ("CWP 4.0 · Kiril", "CWP 4.0"),
    ("«Sonny · Kiril»", "«Sonny · CWP»"),
    ("Kiril", "CWP"),
    ("KIRIL", "CWP"),
]
DOMAIN = re.compile(r"kiril\.nostromo2122\.synology\.me")
KEEP_LINES = (
    "CWP|Kiril",          # parsers que aceptan paquetes 4.0
    "kiril_rebrand",      # referencias históricas al script de 4.0
)
TEXT_EXT = {".py", ".ts", ".tsx", ".css", ".md", ".yml", ".yaml", ".sh", ".command", ".html", ".svg", ".example",
            ".json", ".txt"}
SKIP_DIRS = {".git", "node_modules", "datos", "backups", "_para_borrar", "dist", "__pycache__", ".cursor"}
SKIP_FILES = {"cwp_rebrand.py", "kiril_rebrand.py", "package-lock.json"}


def sub_text(s: str) -> str:
    out = []
    for line in s.splitlines(keepends=True):
        if any(k in line for k in KEEP_LINES) or DOMAIN.search(line):
            # En las líneas con el dominio solo se cambia la marca fuera del dominio
            if DOMAIN.search(line) and not any(k in line for k in KEEP_LINES):
                parts = DOMAIN.split(line)
                doms = DOMAIN.findall(line)
                fixed = [_sub(p) for p in parts]
                line = "".join(a + (doms[i] if i < len(doms) else "") for i, a in enumerate(fixed))
            out.append(line)
            continue
        out.append(_sub(line))
    return "".join(out)


def _sub(s: str) -> str:
    for a, b in PAIRS:
        s = s.replace(a, b)
    return s


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    root = Path(args[0] if args else Path(__file__).resolve().parents[1])
    changed: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name in SKIP_FILES or any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.suffix not in TEXT_EXT and not p.name.startswith(".env"):
            continue
        if p.name in (".env.mac", ".env.nas", ".env.despliegue"):
            continue  # secretos locales: no se tocan
        try:
            s = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new = sub_text(s)
        # Sonny de la plataforma: semilla «cwp»
        if p.name == "sonnyModel.ts":
            new = new.replace("PLATFORM_SEED = 'kiril'", "PLATFORM_SEED = 'cwp'")
        if new != s:
            changed.append(p)
            if not dry:
                p.write_text(new, encoding="utf-8")
    print(f"{'(ensayo) ' if dry else ''}{len(changed)} ficheros con la marca CWP")
    for p in changed:
        print("  ·", p.relative_to(root))


if __name__ == "__main__":
    main()
