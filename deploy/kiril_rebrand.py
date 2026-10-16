#!/usr/bin/env python3
"""CWP 4.0 · Rótulo «Kiril» en la aplicación.

La marca visible (consola, API, avisos, textos que leen los agentes) pasa a «Kiril».
Carpetas, ficheros, variables CWP_*, .env, contenedores, scripts y comentarios del código
siguen como CWP. Idempotente: se puede volver a aplicar tras fusionar cambios de 3.x.

    python3 deploy/kiril_rebrand.py [--dry-run] [raíz]

Qué toca:
  - Python (backend/app, mcp-servers): solo literales de texto que no son docstrings.
  - TypeScript/TSX (frontend/src): líneas que no son comentario.
  - Markdown del contenido de los paquetes (paquetes/*/paquete/**.md): lo cargan como
    misiones, KB y SOP, y lo leen los agentes.
  - Logotipo, título, nombre de producto y versión 4.0.0.
Nunca toca identificadores (CWP_X, MCP-CWP-CORE, cwp-mac.sh, CwpLogo…).
"""
from __future__ import annotations

import io
import re
import sys
import tokenize
from pathlib import Path

BRAND = "Kiril"
VERSION = "4.0.0"

# «CWP», «CWP 3.2», «CWP Spider» → «Kiril», «Kiril Spider». No toca CWP_X, X-CWP, CWP-X, /cwp, .CWP
RX = re.compile(r"(?<![\w/.\-$])CWP(?:\s+\d+(?:\.\d+)+)?(?![\w\-/])")
RX_PAIR = re.compile(r"CWP(?:\s+\d+(?:\.\d+)+)?\s*(?:—|-|\()\s*Cognition Workers Platform\)?")
RX_LONG = re.compile(r"Cognition Workers Platform|Cognition Workers(?! ?[A-Z_])")

SKIP_PY = {
    # Formatos de intercambio y cabeceras técnicas que otros sistemas reconocen.
    "agent_bundle_export.py",
}


def sub_text(s: str) -> str:
    s = RX_PAIR.sub(BRAND, s)
    s = RX_LONG.sub(BRAND, s)
    return RX.sub(BRAND, s)


# ───────────────────────── Python ─────────────────────────


def _is_docstring(prev_sig: tokenize.TokenInfo | None) -> bool:
    return prev_sig is None or prev_sig.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING)


def rebrand_py(src: str) -> str:
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    lines = src.splitlines(keepends=True)
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln))
    edits: list[tuple[int, int, str]] = []
    prev_sig = None
    for t in toks:
        if t.type == tokenize.STRING and not _is_docstring(prev_sig):
            # regex literales (r"…|CWP") y cadenas que son identificadores no se tocan
            lit = t.string
            prefix = re.match(r"[A-Za-z]*", lit).group(0).lower()
            line = lines[t.start[0] - 1]
            # Valores de configuración y rutas/nombres de recursos ya creados siguen como CWP.
            protected = ("getenv" in line or "environ" in line or "datos/" in lit or "{nombre_org}" in lit)
            if "r" not in prefix and not protected:
                new = sub_text(lit)
                if new != lit:
                    a = offs[t.start[0] - 1] + t.start[1]
                    b = offs[t.end[0] - 1] + t.end[1]
                    edits.append((a, b, new))
        if t.type not in (tokenize.NL, tokenize.COMMENT):
            prev_sig = t
    for a, b, new in reversed(edits):
        src = src[:a] + new + src[b:]
    return src


# ───────────────────────── TypeScript ─────────────────────────

_TS_COMMENT = re.compile(r"^\s*(//|\*|/\*)")


def rebrand_ts(src: str) -> str:
    out = []
    in_block = False
    for line in src.splitlines(keepends=True):
        s = line.strip()
        if in_block:
            out.append(line)
            if "*/" in s:
                in_block = False
            continue
        if s.startswith("/*") and "*/" not in s:
            in_block = True
            out.append(line)
            continue
        if _TS_COMMENT.match(line):
            out.append(line)
            continue
        # Comentario al final de la línea: solo se cambia la parte de código.
        code, sep, com = line.partition(" // ")
        out.append(sub_text(code) + sep + com)
    return "".join(out)


# ───────────────────────── Logotipo ─────────────────────────

GLYPHS = {
    "K": ["X...X", "X..X.", "X.X..", "XX...", "X.X..", "X..X.", "X...X"],
    "I": [".XXX.", "..X..", "..X..", "..X..", "..X..", "..X..", ".XXX."],
    "R": ["XXXX.", "X...X", "X...X", "XXXX.", "X.X..", "X..X.", "X...X"],
    "L": ["X....", "X....", "X....", "X....", "X....", "X....", "XXXXX"],
}
PITCH, RADIUS, GAP = 6, 2.4, 2


def _layout(text: str):
    dots, col = [], 0
    for ch in text:
        for y, row in enumerate(GLYPHS[ch]):
            for x, c in enumerate(row):
                if c == "X":
                    dots.append((col + x, y))
        col += 5 + GAP
    return dots, col - GAP


def logo_svg(fill: str, text: str = "KIRIL") -> str:
    dots, cols = _layout(text)
    red = cols + 1
    w, h = (red + 1) * PITCH, 7 * PITCH
    c = "".join(f'<circle cx="{x * PITCH + PITCH / 2:.1f}" cy="{y * PITCH + PITCH / 2:.1f}" r="{RADIUS}"/>' for x, y in dots)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{BRAND}"><g fill="{fill}">{c}</g><circle cx="{red * PITCH + PITCH / 2:.1f}" cy="{PITCH / 2:.1f}" '
            f'r="{RADIUS * 1.15:.2f}" fill="#D71921"/></svg>')


def favicon_svg() -> str:
    dots, cols = _layout("K")
    size = 48
    ox = (size - (cols + 2) * PITCH) / 2 + PITCH / 2
    oy = (size - 7 * PITCH) / 2 + PITCH / 2
    c = "".join(f'<circle cx="{ox + x * PITCH:.1f}" cy="{oy + y * PITCH:.1f}" r="{RADIUS}"/>' for x, y in dots)
    rx = ox + (cols + 1) * PITCH
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">'
            f'<rect width="{size}" height="{size}" rx="10" fill="#000000"/><g fill="#FFFFFF">{c}</g>'
            f'<circle cx="{rx:.1f}" cy="{oy:.1f}" r="{RADIUS * 1.15:.2f}" fill="#D71921"/></svg>')


# ───────────────────────── aplicación ─────────────────────────


def replace_once(path: Path, old: str, new: str, changed: list, dry: bool) -> None:
    s = path.read_text(encoding="utf-8")
    if new in s:
        return
    if old not in s:
        print(f"  ! no encontrado en {path}: {old[:60]!r}")
        return
    changed.append(path)
    if not dry:
        path.write_text(s.replace(old, new), encoding="utf-8")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    root = Path(args[0] if args else Path(__file__).resolve().parents[1])
    changed: list[Path] = []

    def apply(path: Path, fn) -> None:
        s = path.read_text(encoding="utf-8")
        new = fn(s)
        if new != s:
            changed.append(path)
            if not dry:
                path.write_text(new, encoding="utf-8")

    # Marca, título, logotipo y versión
    fe = root / "frontend"
    replace_once(fe / "index.html", "<title>CWP · Cognition Workers Platform</title>", f"<title>{BRAND}</title>", changed, dry)
    replace_once(fe / "src/components/CwpLogo.tsx", "const WORDMARK = layout('CWP');", "const WORDMARK = layout('KIRIL');", changed, dry)
    replace_once(fe / "src/components/CwpLogo.tsx", "const MARK = layout('C');", "const MARK = layout('K');", changed, dry)
    replace_once(fe / "src/components/CwpLogo.tsx", "const GLYPHS: Record<string, string[]> = {\n",
                 "const GLYPHS: Record<string, string[]> = {\n"
                 + "".join(f"  {k}: {GLYPHS[k]!r},\n".replace('"', "'") for k in "KIRL"), changed, dry)
    replace_once(fe / "src/theme/designTokens.ts", "productLongName: 'Cognition Workers Platform',", "productLongName: '',", changed, dry)
    replace_once(fe / "src/theme/designTokens.ts", "companyName: 'Cognition Workers',", f"companyName: '{BRAND}',", changed, dry)
    # Sin nombre largo: no se pinta la línea bajo el logotipo
    replace_once(fe / "src/components/ConsolaLayout.tsx",
                 "            <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>\n"
                 "              {brandAssets.productLongName}\n            </Typography>",
                 "            {brandAssets.productLongName && (\n"
                 "              <Typography sx={{ ...monoLabelSx, color: colors.sidebar.textDisabled }}>\n"
                 "                {brandAssets.productLongName}\n              </Typography>\n            )}", changed, dry)
    replace_once(fe / "src/components/AuthSplitLayout.tsx",
                 "            <Typography\n              component=\"h1\"",
                 "            {brandAssets.productLongName && <Typography\n              component=\"h1\"", changed, dry)
    replace_once(fe / "src/components/AuthSplitLayout.tsx",
                 "              {brandAssets.productLongName}\n            </Typography>",
                 "              {brandAssets.productLongName}\n            </Typography>}", changed, dry)
    replace_once(fe / "package.json", '"version": "0.1.0"', f'"version": "{VERSION}"', changed, dry)
    replace_once(root / "backend/app/main.py", 'version="3.2.0"', f'version="{VERSION}"', changed, dry)
    logos = fe / "public/assets/logos"
    for name, svg in (("cwp-logo.svg", logo_svg("#FFFFFF")), ("cwp-logo-dark.svg", logo_svg("#000000")),
                      ("cwp-mark.svg", logo_svg("#FFFFFF", "K")), ("favicon.svg", favicon_svg())):
        p = logos / name
        if p.read_text(encoding="utf-8") != svg:
            changed.append(p)
            if not dry:
                p.write_text(svg, encoding="utf-8")


    for base in ("backend/app", "mcp-servers/servers", "mcp-servers/shared"):
        for p in sorted((root / base).rglob("*.py")):
            if p.name not in SKIP_PY:
                apply(p, rebrand_py)
    for p in sorted((root / "frontend/src").rglob("*.ts*")):
        if ".test." not in p.name:
            apply(p, rebrand_ts)
    for p in sorted(root.glob("paquetes/*/paquete/**/*.md")):
        apply(p, sub_text)
    # Tests que comprueban textos con marca
    for p in sorted((root / "backend/tests").glob("test_run_trace*.py")):
        apply(p, lambda s: s.replace('"CWP · TRAZABILIDAD DE CICLO"', f'"{BRAND} · TRAZABILIDAD DE CICLO"'))
    # Los parsers de los kits reconocen «Kiril» como emisor/suscriptor igual que «CWP».
    for p in sorted(root.glob("paquetes/*/cwp_load.py")):
        apply(p, lambda s: s.replace('[A-Z]|CWP"', '[A-Z]|CWP|Kiril"').replace('HUM-\\d\\d|CWP"', 'HUM-\\d\\d|CWP|Kiril"'))

    print(f"{'(ensayo) ' if dry else ''}{len(set(changed))} ficheros con la marca {BRAND}")
    for p in sorted(set(changed)):
        print("  ·", p.relative_to(root))


if __name__ == "__main__":
    main()
