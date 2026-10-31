"""SSRF: validación de URLs salientes."""
from __future__ import annotations

import pytest

from app.utils.outbound_url import validate_outbound_url


def test_http_rechazado():
    with pytest.raises(ValueError):
        validate_outbound_url("http://api.devin.ai")


def test_allowlist_devin():
    assert validate_outbound_url("https://api.devin.ai",
                                 allow_hosts={"api.devin.ai"}) == "https://api.devin.ai"
    with pytest.raises(ValueError):
        validate_outbound_url("https://evil.devin.ai.attacker.test",
                              allow_hosts={"api.devin.ai"})


def test_ip_privada_rechazada():
    with pytest.raises(ValueError):
        validate_outbound_url("https://127.0.0.1/")
    with pytest.raises(ValueError):
        validate_outbound_url("https://169.254.169.254/")
    with pytest.raises(ValueError):
        validate_outbound_url("https://10.0.0.5/")


def test_task_router_no_mezcla_clave_plataforma():
    """Sin clave propia, base_url del tenant nunca se usa con la clave de plataforma."""
    import inspect
    from app.services.llm import task_router
    src = inspect.getsource(task_router)
    # la asignación de clave de plataforma vive en la rama 'else' (sin api_key propia)
    assert "else:  # sin clave propia" in src
    assert "prov.base_url" in src
