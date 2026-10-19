"""CWP 5.0 · «Kiril» → «CWP» en los documentos del almacén de conocimiento de todas las empresas.

Idempotente. Lo lanza el arranque (entrypoint.sh) una sola vez: deja la marca
<LOCAL_STORAGE_ROOT>/.marca-cwp. Para repetirlo: python scripts/marca_cwp.py --forzar
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PAIRS = [("CWP 5.0 (Kiril)", "CWP 5.0"), ("CWP 4.0 (Kiril)", "CWP 4.0"), ("Kiril (CWP 5.0)", "CWP 5.0"),
         ("Kiril (CWP 4.0)", "CWP 4.0"), ("Kiril", "CWP"), ("KIRIL", "CWP")]
TEXT = (".md", ".txt", ".csv", ".json", ".yaml", ".yml", ".html")


def _fix(s: str) -> str:
    for a, b in PAIRS:
        s = s.replace(a, b)
    return s


def run() -> int:
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope, tenant_scope
    from app.services.knowledge_storage import get_knowledge_storage
    from app.services.tenant_service import all_tenants

    with system_scope():
        db = SessionLocal()
        try:
            tenants = [str(t.id) for t in all_tenants(db)]
        finally:
            db.close()
    total = 0
    for tid in tenants:
        with tenant_scope(tid):
            st = get_knowledge_storage()
            pending = [""]
            while pending:
                prefix = pending.pop()
                try:
                    entries = st.list(prefix)
                except Exception:  # noqa: BLE001
                    continue
                for e in entries:
                    if e.is_folder:
                        pending.append(e.path if e.path.endswith("/") else f"{e.path}/")
                        continue
                    if not e.path.lower().endswith(TEXT):
                        continue
                    try:
                        raw = st.load(e.path).decode("utf-8")
                    except Exception:  # noqa: BLE001
                        continue
                    new = _fix(raw)
                    if new != raw:
                        st.save(e.path, new.encode("utf-8"))
                        total += 1
    return total


def main() -> int:
    root = Path(os.getenv("LOCAL_STORAGE_ROOT") or "/data/cwp")
    marker = root / ".marca-cwp"
    if marker.exists() and "--forzar" not in sys.argv:
        return 0
    n = run()
    print(f"Marca CWP: {n} documentos actualizados")
    try:
        root.mkdir(parents=True, exist_ok=True)
        marker.write_text("hecho\n", encoding="utf-8")
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
