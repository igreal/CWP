"""Almacén de la base de conocimiento (grafo de .md + plantillas) en Blob Storage.

El conocimiento vive como ficheros bajo un contenedor propio (`knowledge`),
organizado en carpetas por área (legal/, ocupacion/, …). Cada carpeta lleva su
README.md índice, de forma que un agente navega el grafo leyendo índices y
bajando solo a lo que necesita, en vez de recibir todo el catálogo en el prompt.

Misma filosofía que run_file_storage:
- PRO: Azure Blob Storage por connection string; Managed Identity disponible.
- On-prem (ZGX): disco local bajo LOCAL_STORAGE_ROOT/<KNOWLEDGE_CONTAINER>.
- Local/CI con Azurite (opcional).
- Tests unitarios: memoria.
FAIL-CLOSED: en production sin almacén configurado el arranque FALLA.

Este módulo solo mueve bytes y lista rutas; los permisos por área se resuelven
en knowledge_access (SQL), nunca aquí.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from datetime import datetime

from app.core.config import settings


class KnowledgeStorageError(Exception):
    """Fallo del almacén de conocimiento (blob inaccesible, ruta inexistente…)."""


class KnowledgePathError(ValueError):
    """Ruta de conocimiento inválida (path traversal, caracteres de control…)."""


_CTRL_RE = re.compile(r"[\x00-\x1F\x7F]")
MAX_PATH_CHARS = 300


def normalize_knowledge_path(raw: object, *, allow_empty: bool = False) -> str:
    """Normaliza una ruta relativa del contenedor de conocimiento.

    Las rutas llegan de orígenes no confiables (LLM, query params): se rechaza
    cualquier intento de traversal o marcado raro en vez de intentar arreglarlo.
    """
    text = str(raw or "").strip().replace("\\", "/")
    while "//" in text:
        text = text.replace("//", "/")
    text = text.lstrip("/")
    if not text:
        if allow_empty:
            return ""
        raise KnowledgePathError("La ruta no puede estar vacía")
    if len(text) > MAX_PATH_CHARS:
        raise KnowledgePathError(f"Ruta demasiado larga (máximo {MAX_PATH_CHARS} caracteres)")
    if _CTRL_RE.search(text):
        raise KnowledgePathError("La ruta contiene caracteres de control")
    segments = text.rstrip("/").split("/")
    for seg in segments:
        if not seg or seg in (".", ".."):
            raise KnowledgePathError(f"Ruta inválida: {text}")
    return text


def folder_prefix(path: str) -> str:
    """Prefijo de carpeta ('' = raíz): siempre con barra final salvo la raíz."""
    normalized = normalize_knowledge_path(path, allow_empty=True)
    if not normalized:
        return ""
    return normalized if normalized.endswith("/") else normalized + "/"


@dataclass
class KnowledgeEntry:
    """Entrada de un listado: carpeta o fichero directamente bajo el prefijo."""

    path: str
    name: str
    is_folder: bool
    size_bytes: int | None = None
    updated_at: str | None = None


class MemoryKnowledgeStorage:
    """Almacén en memoria para tests. No persiste: no usar fuera de tests/CI."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}

    def save(self, path: str, content: bytes) -> None:
        self._blobs[path] = bytes(content)

    def load(self, path: str) -> bytes:
        try:
            return self._blobs[path]
        except KeyError:
            raise KnowledgeStorageError(f"No existe el documento: {path}") from None

    def delete(self, path: str) -> None:
        self._blobs.pop(path, None)

    def exists(self, path: str) -> bool:
        return path in self._blobs

    def list(self, prefix: str) -> list[KnowledgeEntry]:
        folders: set[str] = set()
        files: list[KnowledgeEntry] = []
        for blob_path, content in sorted(self._blobs.items()):
            if not blob_path.startswith(prefix):
                continue
            rest = blob_path[len(prefix):]
            if not rest:
                continue
            if "/" in rest:
                folders.add(rest.split("/", 1)[0])
            else:
                files.append(
                    KnowledgeEntry(
                        path=blob_path,
                        name=rest,
                        is_folder=False,
                        size_bytes=len(content),
                    )
                )
        folder_entries = [
            KnowledgeEntry(path=f"{prefix}{name}/", name=name, is_folder=True)
            for name in sorted(folders)
        ]
        return folder_entries + files


class LocalKnowledgeStorage:
    """Disco local (volumen Docker / NAS). Misma interfaz que Blob."""

    def __init__(self) -> None:
        from app.services.local_file_store import LocalFileStore, LocalStoreError

        try:
            self._store = LocalFileStore(settings.LOCAL_STORAGE_ROOT, settings.KNOWLEDGE_CONTAINER)
        except LocalStoreError as exc:
            raise KnowledgeStorageError(str(exc)) from exc

    def save(self, path: str, content: bytes) -> None:
        from app.services.local_file_store import LocalStoreError

        try:
            self._store.save(path, content)
        except LocalStoreError as exc:
            raise KnowledgeStorageError(f"No se pudo guardar el documento: {exc}") from exc

    def load(self, path: str) -> bytes:
        from app.services.local_file_store import LocalStoreError

        try:
            return self._store.load(path)
        except FileNotFoundError:
            raise KnowledgeStorageError(f"No existe el documento: {path}") from None
        except LocalStoreError as exc:
            raise KnowledgeStorageError(f"No se pudo leer el documento: {exc}") from exc

    def delete(self, path: str) -> None:
        from app.services.local_file_store import LocalStoreError

        try:
            self._store.delete(path)
        except LocalStoreError as exc:
            raise KnowledgeStorageError(f"No se pudo borrar el documento: {exc}") from exc

    def exists(self, path: str) -> bool:
        from app.services.local_file_store import LocalStoreError

        try:
            return self._store.exists(path)
        except LocalStoreError as exc:
            raise KnowledgeStorageError(f"No se pudo comprobar el documento: {exc}") from exc

    def list(self, prefix: str) -> list[KnowledgeEntry]:
        from app.services.local_file_store import LocalStoreError

        try:
            folders, files = self._store.list_dir(prefix)
        except LocalStoreError as exc:
            raise KnowledgeStorageError(f"No se pudo listar el conocimiento: {exc}") from exc
        return [
            KnowledgeEntry(path=f"{prefix}{name}/", name=name, is_folder=True) for name in folders
        ] + [
            KnowledgeEntry(
                path=f"{prefix}{name}",
                name=name,
                is_folder=False,
                size_bytes=size,
                updated_at=mtime,
            )
            for name, size, mtime in files
        ]


class AzureBlobKnowledgeStorage:
    """Blob Storage real (o Azurite). Cliente perezoso y contenedor auto-creado."""

    def __init__(self) -> None:
        self._container = None
        self._lock = threading.Lock()

    def _client(self):
        if self._container is not None:
            return self._container
        with self._lock:
            if self._container is not None:
                return self._container
            from azure.storage.blob import BlobServiceClient

            conn = (settings.AZURE_STORAGE_CONNECTION_STRING or "").strip()
            if conn:
                service = BlobServiceClient.from_connection_string(conn)
            else:
                from azure.identity import DefaultAzureCredential

                account_url = (settings.AZURE_STORAGE_ACCOUNT_URL or "").strip()
                if not account_url:
                    raise KnowledgeStorageError(
                        "Sin configuración de Azure Storage para la base de conocimiento"
                    )
                service = BlobServiceClient(account_url, credential=DefaultAzureCredential())
            container = service.get_container_client(settings.KNOWLEDGE_CONTAINER)
            try:
                if not container.exists():
                    container.create_container()
            except Exception as exc:
                raise KnowledgeStorageError(
                    f"El contenedor «{settings.KNOWLEDGE_CONTAINER}» no se pudo verificar ni crear: {exc}"
                ) from exc
            self._container = container
            return self._container

    def save(self, path: str, content: bytes) -> None:
        try:
            self._client().upload_blob(name=path, data=content, overwrite=True)
        except KnowledgeStorageError:
            raise
        except Exception as exc:
            raise KnowledgeStorageError(f"No se pudo guardar el documento: {exc}") from exc

    def load(self, path: str) -> bytes:
        try:
            return self._client().download_blob(path).readall()
        except KnowledgeStorageError:
            raise
        except Exception as exc:
            message = str(exc)
            if "BlobNotFound" in message or "404" in message:
                raise KnowledgeStorageError(f"No existe el documento: {path}") from exc
            raise KnowledgeStorageError(f"No se pudo leer el documento: {exc}") from exc

    def delete(self, path: str) -> None:
        try:
            self._client().delete_blob(path)
        except KnowledgeStorageError:
            raise
        except Exception as exc:
            message = str(exc)
            if "BlobNotFound" in message or "404" in message:
                return
            raise KnowledgeStorageError(f"No se pudo borrar el documento: {exc}") from exc

    def exists(self, path: str) -> bool:
        try:
            return self._client().get_blob_client(path).exists()
        except KnowledgeStorageError:
            raise
        except Exception as exc:
            raise KnowledgeStorageError(f"No se pudo comprobar el documento: {exc}") from exc

    def list(self, prefix: str) -> list[KnowledgeEntry]:
        try:
            folders: list[KnowledgeEntry] = []
            files: list[KnowledgeEntry] = []
            for item in self._client().walk_blobs(name_starts_with=prefix, delimiter="/"):
                # BlobPrefix (carpeta virtual) tiene .prefix; BlobProperties no.
                if hasattr(item, "prefix"):
                    full = item.name
                    name = full[len(prefix):].rstrip("/")
                    folders.append(KnowledgeEntry(path=full, name=name, is_folder=True))
                else:
                    updated = getattr(item, "last_modified", None)
                    files.append(
                        KnowledgeEntry(
                            path=item.name,
                            name=item.name[len(prefix):],
                            is_folder=False,
                            size_bytes=getattr(item, "size", None),
                            updated_at=(
                                updated.isoformat() if isinstance(updated, datetime) else None
                            ),
                        )
                    )
            folders.sort(key=lambda e: e.name)
            files.sort(key=lambda e: e.name)
            return folders + files
        except KnowledgeStorageError:
            raise
        except Exception as exc:
            raise KnowledgeStorageError(f"No se pudo listar el conocimiento: {exc}") from exc


_storage = None
_storage_lock = threading.Lock()


class TenantPrefixedStorage:
    """Multiempresa: cada empresa ve solo su subárbol del almacén.

    Las rutas lógicas (``general/README.md``) no cambian para el resto del código; en
    el almacén físico se guardan bajo el prefijo de la empresa (``t/<id>/…``). La
    empresa migrada desde una instalación de una sola empresa conserva prefijo vacío.
    """

    def __init__(self, inner, prefix: str) -> None:
        self._inner = inner
        self._prefix = prefix

    def _p(self, path: str) -> str:
        return f"{self._prefix}{path}" if self._prefix else path

    def save(self, path: str, content: bytes) -> None:
        self._inner.save(self._p(path), content)

    def load(self, path: str) -> bytes:
        return self._inner.load(self._p(path))

    def delete(self, path: str) -> None:
        self._inner.delete(self._p(path))

    def exists(self, path: str) -> bool:
        return self._inner.exists(self._p(path))

    def list(self, prefix: str) -> list[KnowledgeEntry]:
        entries = self._inner.list(self._p(prefix))
        if not self._prefix:
            # Prefijo vacío: se ocultan los subárboles de otras empresas
            return [e for e in entries if not (e.is_folder and e.path in ("t/",))]
        n = len(self._prefix)
        return [
            KnowledgeEntry(path=e.path[n:] if e.path.startswith(self._prefix) else e.path, name=e.name,
                           is_folder=e.is_folder, size_bytes=e.size_bytes, updated_at=e.updated_at)
            for e in entries
        ]


_prefix_cache: dict[str, str] = {}


def tenant_storage_prefix(tenant_id: str) -> str:
    if tenant_id in _prefix_cache:
        return _prefix_cache[tenant_id]
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope
    from app.models.tenant import Tenant

    with system_scope():
        db = SessionLocal()
        try:
            t = db.get(Tenant, tenant_id)
            prefix = (t.settings or {}).get("storage_prefix") if t else None
        finally:
            db.close()
    if prefix is None:
        prefix = f"t/{tenant_id}/"
    _prefix_cache[tenant_id] = prefix
    return prefix


def get_knowledge_storage():
    """Almacén de la empresa actual (sin empresa: el almacén raíz, solo plataforma)."""
    from app.core.tenancy import current_tenant_id

    base = _get_base_knowledge_storage()
    tid = current_tenant_id()
    if not tid:
        return base
    return TenantPrefixedStorage(base, tenant_storage_prefix(tid))


def _get_base_knowledge_storage():
    """Singleton del almacén según configuración (auto | local | azure | memory)."""
    global _storage
    if _storage is not None:
        return _storage
    with _storage_lock:
        if _storage is not None:
            return _storage
        backend = (settings.KNOWLEDGE_BACKEND or "auto").strip().lower()
        has_azure = bool(
            (settings.AZURE_STORAGE_CONNECTION_STRING or "").strip()
            or (settings.AZURE_STORAGE_ACCOUNT_URL or "").strip()
        )
        has_local = bool((settings.LOCAL_STORAGE_ROOT or "").strip())
        if backend == "azure" or (backend == "auto" and has_azure):
            _storage = AzureBlobKnowledgeStorage()
        elif backend == "local" or (backend == "auto" and has_local):
            _storage = LocalKnowledgeStorage()
        elif settings.ENVIRONMENT == "production":
            raise KnowledgeStorageError(
                "Sin almacén de conocimiento en producción: define "
                "LOCAL_STORAGE_ROOT o AZURE_STORAGE_CONNECTION_STRING (o AZURE_STORAGE_ACCOUNT_URL). "
                "El almacén en memoria pierde el conocimiento al reciclar la réplica."
            )
        else:
            _storage = MemoryKnowledgeStorage()
        return _storage


def reset_knowledge_storage() -> None:
    """Solo para tests: fuerza a reconstruir el singleton."""
    global _storage
    with _storage_lock:
        _storage = None
