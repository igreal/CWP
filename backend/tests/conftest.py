"""Aislamiento: los tests no heredan el overlay de Ajustes de la BD local."""
import pytest


@pytest.fixture(autouse=True)
def _ignore_ajustes_overlay(request, monkeypatch):
    if request.module.__name__.endswith("test_platform_runtime_settings"):
        return
    monkeypatch.setattr(
        "app.services.platform_runtime_settings._cached_overrides",
        lambda db=None: {},
    )



_DEFAULT_TID: list[str] = []


@pytest.fixture(scope="session", autouse=True)
def _tenant_context():
    """Multiempresa: cada test corre dentro de la empresa por defecto (como una petición)."""
    from app.core.tenancy import system_scope, tenant_scope

    if not _DEFAULT_TID:
        try:
            from app.core.database import SessionLocal
            from app.services.tenant_service import ensure_default_tenant

            with system_scope():
                db = SessionLocal()
                try:
                    t = ensure_default_tenant(db)
                    if t is not None:
                        _DEFAULT_TID.append(str(t.id))
                finally:
                    db.close()
        except Exception:  # noqa: BLE001 — tests sin base de datos
            pass
    if not _DEFAULT_TID:
        yield None
        return
    with tenant_scope(_DEFAULT_TID[0]):
        yield _DEFAULT_TID[0]
