"""Prueba de humo del almacén de ficheros de ciclos contra Azurite (B1).

Uso (desde el contenedor backend, con el servicio azurite levantado):
    python scripts/smoke_azurite.py
"""
from app.core.config import settings

settings.AZURE_STORAGE_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://azurite:10000/devstoreaccount1;"
)

from app.services.run_file_storage import AzureBlobRunFileStorage, RunFileStorageError  # noqa: E402

storage = AzureBlobRunFileStorage()
ref = "runs/smoke/prueba"
storage.save(ref, b"contenido de humo")
assert storage.load(ref) == b"contenido de humo", "load devolvio contenido distinto"
storage.delete(ref)
try:
    storage.load(ref)
    raise SystemExit("ERROR: load deberia fallar tras delete")
except RunFileStorageError:
    pass
storage.delete(ref)  # idempotente
print("SMOKE AZURITE OK: save/load/delete contra Blob real")
