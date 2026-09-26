"""Almacén de bytes en disco local (sustituto de Azure Blob en el despliegue on-prem).

Lo usan run_file_storage y knowledge_storage cuando el backend es «local».
Cada «contenedor» es una carpeta bajo LOCAL_STORAGE_ROOT (p. ej. /data/kiril/ciclos,
/data/kiril/knowledge), montada como volumen Docker o carpeta del NAS.

Las referencias llegan de orígenes no siempre confiables (rutas de conocimiento
pedidas por el LLM): toda ruta se resuelve y se comprueba que queda dentro de la
carpeta del contenedor. Las escrituras son atómicas (fichero temporal + rename).
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


class LocalStoreError(Exception):
    """Fallo del almacén local (ruta fuera de la raíz, fichero inexistente, E/S)."""


class LocalFileStore:
    def __init__(self, root: str | os.PathLike[str], container: str) -> None:
        if not str(root).strip():
            raise LocalStoreError("LOCAL_STORAGE_ROOT no está definido")
        self.base = (Path(root) / container).resolve()
        try:
            self.base.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise LocalStoreError(f"No se pudo crear la carpeta del almacén {self.base}: {exc}") from exc

    def resolve(self, ref: str) -> Path:
        rel = str(ref or "").replace("\\", "/").lstrip("/")
        if not rel:
            raise LocalStoreError("Referencia vacía")
        target = (self.base / rel).resolve()
        if target != self.base and self.base not in target.parents:
            raise LocalStoreError(f"Ruta fuera del almacén: {ref}")
        return target

    def save(self, ref: str, content: bytes) -> None:
        target = self.resolve(ref)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(bytes(content))
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, target)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except LocalStoreError:
            raise
        except OSError as exc:
            raise LocalStoreError(f"No se pudo guardar {ref}: {exc}") from exc

    def load(self, ref: str) -> bytes:
        target = self.resolve(ref)
        if not target.is_file():
            raise FileNotFoundError(ref)
        try:
            return target.read_bytes()
        except OSError as exc:
            raise LocalStoreError(f"No se pudo leer {ref}: {exc}") from exc

    def delete(self, ref: str) -> None:
        target = self.resolve(ref)
        try:
            target.unlink(missing_ok=True)
        except OSError as exc:
            raise LocalStoreError(f"No se pudo borrar {ref}: {exc}") from exc
        # Limpia carpetas vacías hasta la raíz del contenedor.
        parent = target.parent
        while parent != self.base and self.base in parent.parents:
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent

    def exists(self, ref: str) -> bool:
        return self.resolve(ref).is_file()

    def list_dir(self, prefix: str) -> tuple[list[str], list[tuple[str, int, str]]]:
        """Hijos directos de `prefix` ('' = raíz): (carpetas, [(fichero, tamaño, mtime_iso)])."""
        folder = self.base if not prefix else self.resolve(prefix.rstrip("/"))
        if not folder.is_dir():
            return [], []
        folders: list[str] = []
        files: list[tuple[str, int, str]] = []
        for child in folder.iterdir():
            if child.name.startswith(".tmp-"):
                continue
            if child.is_dir():
                folders.append(child.name)
            elif child.is_file():
                st = child.stat()
                mtime = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat()
                files.append((child.name, st.st_size, mtime))
        folders.sort()
        files.sort(key=lambda f: f[0])
        return folders, files
