"""Almacén en disco local (despliegue on-prem): ficheros de ciclos y conocimiento."""
import pytest

from app.core.config import settings
from app.services import knowledge_storage, run_file_storage
from app.services.local_file_store import LocalFileStore, LocalStoreError


def test_local_store_roundtrip_and_traversal(tmp_path):
    store = LocalFileStore(tmp_path, "ciclos")
    store.save("runs/r1/f1", b"hola")
    assert store.load("runs/r1/f1") == b"hola"
    assert store.exists("runs/r1/f1")
    with pytest.raises(LocalStoreError):
        store.resolve("../fuera")
    with pytest.raises(LocalStoreError):
        store.resolve("runs/../../fuera")
    store.delete("runs/r1/f1")
    assert not store.exists("runs/r1/f1")
    # Borrar lo inexistente no falla; las carpetas vacías se limpian.
    store.delete("runs/r1/f1")
    assert not (tmp_path / "ciclos" / "runs").exists()


def test_run_file_storage_auto_uses_local(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(settings, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "")
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "auto")
    run_file_storage.reset_run_file_storage()
    try:
        storage = run_file_storage.get_run_file_storage()
        assert isinstance(storage, run_file_storage.LocalRunFileStorage)
        storage.save("runs/a/b", b"xyz")
        assert storage.load("runs/a/b") == b"xyz"
        storage.delete("runs/a/b")
        with pytest.raises(run_file_storage.RunFileStorageError):
            storage.load("runs/a/b")
    finally:
        run_file_storage.reset_run_file_storage()


def test_knowledge_storage_local_listing(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(settings, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "")
    monkeypatch.setattr(settings, "KNOWLEDGE_BACKEND", "local")
    knowledge_storage.reset_knowledge_storage()
    try:
        storage = knowledge_storage.get_knowledge_storage()
        # Multiempresa: el almacén de la empresa envuelve al local
        inner = getattr(storage, "_inner", storage)
        assert isinstance(inner, knowledge_storage.LocalKnowledgeStorage)
        storage.save("legal/README.md", b"# Legal")
        storage.save("legal/sub/doc.md", b"doc")
        storage.save("raiz.md", b"r")
        root = storage.list("")
        assert [(e.name, e.is_folder) for e in root] == [("legal", True), ("raiz.md", False)]
        assert root[0].path == "legal/"
        legal = storage.list("legal/")
        assert [(e.path, e.is_folder) for e in legal] == [
            ("legal/sub/", True),
            ("legal/README.md", False),
        ]
        assert legal[1].size_bytes == len(b"# Legal") and legal[1].updated_at
        with pytest.raises(knowledge_storage.KnowledgeStorageError):
            storage.load("legal/no-existe.md")
    finally:
        knowledge_storage.reset_knowledge_storage()
