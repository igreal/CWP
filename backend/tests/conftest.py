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
