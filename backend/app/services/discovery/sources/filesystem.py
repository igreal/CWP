"""File systems montados en solo lectura bajo ``SPIDER_FS_ROOT``.

Config: ``{ruta: "contabilidad", patrones: ["*.xlsx", "*.csv", "*.pdf"], usuarios: {"uid o nombre": "correo"}}``.
El autor sale del propietario del fichero (mapeado a un correo con ``usuarios``). Sin ACL fiable,
el autor de cada edición es el propietario: se marca como tal en el evento.
"""
from __future__ import annotations

import fnmatch
import hashlib
import os
import pwd
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem, SourceError

MAX_HASH_BYTES = 50 * 1024 * 1024
MIME = {".pdf": "application/pdf", ".csv": "text/csv", ".txt": "text/plain",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def _root() -> Path:
    return Path(settings.SPIDER_FS_ROOT).resolve()


def safe_dir(rel: str) -> Path:
    root = _root()
    target = (root / (rel or "").lstrip("/")).resolve()
    if target != root and root not in target.parents:
        raise SourceError("La ruta queda fuera de la raíz montada para la araña")
    if not target.is_dir():
        raise SourceError(f"No existe la carpeta {rel or '/'} dentro de la raíz montada")
    return target


class FilesystemSource(BaseSource):
    kind = "fs"

    def check(self) -> dict[str, Any]:
        d = safe_dir(self.config.get("ruta") or "")
        return {"ok": True, "ruta": str(d)}

    def _owner(self, st: os.stat_result) -> str:
        users = self.config.get("usuarios") or {}
        try:
            name = pwd.getpwuid(st.st_uid).pw_name
        except KeyError:
            name = str(st.st_uid)
        return users.get(name) or users.get(str(st.st_uid)) or f"{name}@ficheros.local"

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        base = safe_dir(self.config.get("ruta") or "")
        patterns = self.config.get("patrones") or ["*"]
        seen: dict[str, float] = dict(cursor.get("mtimes") or {})
        items: list[RawItem] = []
        more = False
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for name in filenames:
                if name.startswith(".") or not any(fnmatch.fnmatch(name.lower(), p.lower()) for p in patterns):
                    continue
                full = Path(dirpath) / name
                try:
                    st = full.stat()
                except OSError:
                    continue
                rel = "/" + str(full.relative_to(_root()))
                prev = seen.get(rel)
                if prev is not None and st.st_mtime <= prev:
                    continue
                items.append(self._item(full, rel, st, first=prev is None))
                seen[rel] = st.st_mtime
                if len(items) >= limit:
                    more = True
                    break
            if more:
                break
        return FetchResult(items=items, cursor={"mtimes": seen}, more=more)

    def _item(self, full: Path, rel: str, st: os.stat_result, first: bool) -> RawItem:
        h = None
        if st.st_size <= MAX_HASH_BYTES:
            digest = hashlib.sha256()
            with open(full, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    digest.update(chunk)
            h = digest.hexdigest()
        low = rel.lower()
        location = "temporal" if any(s in low for s in ("/tmp", "/temp", "borrador")) else (
            "proyecto" if "/proyectos/" in low or "/import" in low else "biblioteca")
        ts = datetime.utcfromtimestamp(st.st_mtime)
        owner = self._owner(st)
        text = None
        if self.wants_content and full.suffix.lower() in (".txt", ".csv", ".md") and st.st_size < 2_000_000:
            text = full.read_text(errors="ignore")[:4000]
        return RawItem(
            external_id="fs:" + rel, kind="fichero", title=full.name, path=rel, mime=MIME.get(full.suffix.lower()),
            size=st.st_size, content_hash=h, editors=[owner], location_kind=location, created=ts, modified=ts,
            text=text, events=[RawEvent(ts=ts, action="crea" if first else "edita", actor_email=owner,
                                        meta={"autor": "propietario"})],
        )
