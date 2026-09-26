"""Errores de hojas_ref sin SQL: filtro 0 filas no se disfraza de columna faltante."""
import pytest

from app.services.mcp_artifacts import apply_derivadas, assert_filtro_dejo_filas, filter_filas


def test_filtro_false_vs_falso_explica_cero_filas():
    filas = [
        {"CD_PROMOCION_PRNX": 9436, "RESERVADO": "Falso"},
        {"CD_PROMOCION_PRNX": 4799, "RESERVADO": "Falso"},
    ]
    kept = filter_filas(filas, {"RESERVADO": False})
    assert kept == []
    with pytest.raises(ValueError, match="no dejó filas") as exc:
        assert_filtro_dejo_filas(filas, kept, {"RESERVADO": False})
    msg = str(exc.value)
    assert "2 de entrada" in msg
    assert "Falso" in msg
    assert "columna «de» no presente" not in msg


def test_apply_derivadas_empty_does_not_blame_column():
    with pytest.raises(ValueError, match="no hay filas") as exc:
        apply_derivadas([], [{"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"}])
    assert "CD_PROMOCION_PRNX" not in str(exc.value)
