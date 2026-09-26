"""Tests PII post-LLM y política compartida."""
from app.services.pii_policy import mask_person_patterns_in_text
from app.services.pii_sanitize import sanitize_html_pii


def test_prinex_id_not_masked_in_prose():
    html = "Resumen del activo VI-007-006-001-00C en José Echegaray 7, CP 15006"
    out = sanitize_html_pii(html)
    assert "VI-007-006-001-00C" in out
    assert "15006" in out
    assert "pii-mask" not in out


def test_email_still_masked():
    html = "Contacto: usuario@empresa.com para más info"
    out = sanitize_html_pii(html)
    assert "usuario@empresa.com" not in out
    assert "pii-mask" in out


def test_spanish_mobile_masked():
    text = "Teléfono 612 345 678 registrado"
    out = mask_person_patterns_in_text(text)
    assert "612 345 678" not in out


def test_prinex_middle_not_treated_as_phone():
    text = "ID VI-007-006-001-00C confirmado"
    out = mask_person_patterns_in_text(text)
    assert "VI-007-006-001-00C" in out
