"""Almacén de binarios de ficheros de ciclos (B1).

Interfaz estrecha (save/load/delete por referencia opaca) para que el resto del
motor no sepa dónde viven los bytes:
- PRO: Azure Blob Storage (`staakirilpro`, contenedor `ciclos`) por connection
  string con clave de cuenta (secreto de la Container App); la vía de Managed
  Identity (ACCOUNT_URL + DefaultAzureCredential) queda disponible para cuando
  exista el rol de plano de datos.
- On-prem (ZGX): disco local bajo LOCAL_STORAGE_ROOT/<RUN_FILES_CONTAINER>.
- Local/CI con Azurite por connection string (opcional).
- Tests unitarios / CI sin emulador: memoria.

FAIL-CLOSED: en production sin almacén configurado el arranque FALLA. La
memoria pierde los ficheros al reciclar la réplica y se lleva la cadena de
evidencias del ciclo en silencio; mejor arranque roto y visible.

La tabla run_files guarda los metadatos; aquí solo se mueven bytes.
"""
from __future__ import annotations

import threading

from app.core.config import settings


class RunFileStorageError(Exception):
    """Fallo del almacén de ficheros (blob inaccesible, referencia inexistente…)."""


class MemoryRunFileStorage:
    """Almacén en memoria para tests. No persiste: no usar fuera de tests/CI."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}

    def save(self, ref: str, content: bytes) -> None:
        self._blobs[ref] = bytes(content)

    def load(self, ref: str) -> bytes:
        try:
            return self._blobs[ref]
        except KeyError:
            raise RunFileStorageError(f"Referencia no encontrada: {ref}") from None

    def delete(self, ref: str) -> None:
        self._blobs.pop(ref, None)


class LocalRunFileStorage:
    """Disco local (volumen Docker / NAS). Misma interfaz que Blob."""

    def __init__(self) -> None:
        from app.services.local_file_store import LocalFileStore, LocalStoreError

        try:
            self._store = LocalFileStore(settings.LOCAL_STORAGE_ROOT, settings.RUN_FILES_CONTAINER)
        except LocalStoreError as exc:
            raise RunFileStorageError(str(exc)) from exc

    def save(self, ref: str, content: bytes) -> None:
        from app.services.local_file_store import LocalStoreError

        try:
            self._store.save(ref, content)
        except LocalStoreError as exc:
            raise RunFileStorageError(str(exc)) from exc

    def load(self, ref: str) -> bytes:
        from app.services.local_file_store import LocalStoreError

        try:
            return self._store.load(ref)
        except FileNotFoundError:
            raise RunFileStorageError(f"Referencia no encontrada: {ref}") from None
        except LocalStoreError as exc:
            raise RunFileStorageError(str(exc)) from exc

    def delete(self, ref: str) -> None:
        from app.services.local_file_store import LocalStoreError

        try:
            self._store.delete(ref)
        except LocalStoreError as exc:
            raise RunFileStorageError(str(exc)) from exc


class AzureBlobRunFileStorage:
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
                    raise RunFileStorageError("Sin configuración de Azure Storage para ficheros de ciclos")
                service = BlobServiceClient(account_url, credential=DefaultAzureCredential())
            container = service.get_container_client(settings.RUN_FILES_CONTAINER)
            # Fail-closed: si no se puede verificar el contenedor, el almacén no
            # está operativo. Asumir "ya existirá" convierte un problema de
            # permisos en pérdidas silenciosas más adelante.
            try:
                if not container.exists():
                    container.create_container()
            except Exception as exc:
                raise RunFileStorageError(
                    f"El contenedor «{settings.RUN_FILES_CONTAINER}» no se pudo verificar ni crear: {exc}"
                ) from exc
            self._container = container
            return self._container

    def save(self, ref: str, content: bytes) -> None:
        try:
            self._client().upload_blob(name=ref, data=content, overwrite=True)
        except RunFileStorageError:
            raise
        except Exception as exc:
            raise RunFileStorageError(f"No se pudo guardar el fichero en el almacén: {exc}") from exc

    def load(self, ref: str) -> bytes:
        try:
            return self._client().download_blob(ref).readall()
        except RunFileStorageError:
            raise
        except Exception as exc:
            raise RunFileStorageError(f"No se pudo leer el fichero del almacén: {exc}") from exc

    def delete(self, ref: str) -> None:
        try:
            self._client().delete_blob(ref)
        except RunFileStorageError:
            raise
        except Exception as exc:
            message = str(exc)
            if "BlobNotFound" in message or "404" in message:
                return
            raise RunFileStorageError(f"No se pudo borrar el fichero del almacén: {exc}") from exc


_storage = None
_storage_lock = threading.Lock()


def get_run_file_storage():
    """Singleton del almacén según configuración (auto | local | azure | memory)."""
    global _storage
    if _storage is not None:
        return _storage
    with _storage_lock:
        if _storage is not None:
            return _storage
        backend = (settings.RUN_FILES_BACKEND or "auto").strip().lower()
        has_azure = bool(
            (settings.AZURE_STORAGE_CONNECTION_STRING or "").strip()
            or (settings.AZURE_STORAGE_ACCOUNT_URL or "").strip()
        )
        has_local = bool((settings.LOCAL_STORAGE_ROOT or "").strip())
        if backend == "azure" or (backend == "auto" and has_azure):
            _storage = AzureBlobRunFileStorage()
        elif backend == "local" or (backend == "auto" and has_local):
            _storage = LocalRunFileStorage()
        elif settings.ENVIRONMENT == "production":
            # Fail-closed: nunca memoria en producción, ni siquiera pedida explícitamente.
            raise RunFileStorageError(
                "Sin almacén de ficheros de ciclos en producción: define "
                "LOCAL_STORAGE_ROOT o AZURE_STORAGE_CONNECTION_STRING (o AZURE_STORAGE_ACCOUNT_URL). "
                "El almacén en memoria pierde los ficheros al reciclar la réplica."
            )
        else:
            _storage = MemoryRunFileStorage()
        return _storage


def reset_run_file_storage() -> None:
    """Solo para tests: fuerza a reconstruir el singleton."""
    global _storage
    with _storage_lock:
        _storage = None
