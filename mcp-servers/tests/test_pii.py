"""Enmascarado PII compartido: defecto invertido, valor entero, recuento por columna.

Cubre la librería y los conectores que la usan (activos/newmmt, judicial/sae,
ocupación/gdp, prinex, sareb). No particulariza la lógica: los nombres de
columna son fixtures de regresión.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.pii import (
    PII_MARKER,
    PII_STATS_KEY,
    attach_pii_stats,
    mask_record,
    mask_record_with_stats,
    mask_records_with_stats,
)

# Código concatenado con dígitos suficientes para disparar el PHONE_RE antiguo.
_CODE = "CH-000-042-888-144-99-4100-7000"
_PHONE = "600 123 456"


def _has_partial_mask(value: object) -> bool:
    if not isinstance(value, str) or PII_MARKER not in value:
        return False
    return value != PII_MARKER


def _assert_no_partial(record: dict) -> None:
    for value in record.values():
        assert not _has_partial_mask(value)


def test_unknown_code_column_is_left_intact():
    out = mask_record({"CLAVE_COMPUESTA": _CODE})
    assert out["CLAVE_COMPUESTA"] == _CODE
    _assert_no_partial(out)


def test_phone_person_field_is_wholly_masked():
    out = mask_record({"TELEFONO_CONTACTO": _PHONE})
    assert out["TELEFONO_CONTACTO"] == PII_MARKER
    _assert_no_partial(out)


def test_free_text_still_masks_phone():
    out = mask_record({"OBSERVACIONES": f"llamar al {_PHONE.replace(' ', '')}"})
    assert out["OBSERVACIONES"] == PII_MARKER
    assert "600" not in out["OBSERVACIONES"]
    _assert_no_partial(out)


def test_email_still_applies_to_unknown_columns():
    out = mask_record({"NOTA_INTERNA": "avisar a alguien@empresa.es"})
    assert out["NOTA_INTERNA"] == PII_MARKER
    _assert_no_partial(out)


def test_unknown_column_without_email_is_not_phone_scanned():
    out = mask_record({"CODIGO_CONTRATO": "99-4100-7000-888-144"})
    assert out["CODIGO_CONTRATO"] == "99-4100-7000-888-144"


def test_select_star_code_columns_survive():
    """SELECT * de una ficha: columnas de código no se comen. Sin lista blanca."""
    row = {
        "CLAVE_COMPUESTA": _CODE,
        "CODIGO_INMUEBLE_COMPLETO": "CH-000-042-043-722",
        "CODIGO_PROMOCION": "000-042-888",
        "REFERENCIA_CATASTRAL": "1234567VK3516N0001AB",
        "nombre": "Ana",
        "TELEFONO_CONTACTO": "600123456",
    }
    out, stats = mask_record_with_stats(row)
    assert out["CLAVE_COMPUESTA"] == _CODE
    assert out["CODIGO_INMUEBLE_COMPLETO"] == "CH-000-042-043-722"
    assert out["CODIGO_PROMOCION"] == "000-042-888"
    assert out["REFERENCIA_CATASTRAL"] == "1234567VK3516N0001AB"
    assert out["nombre"] == PII_MARKER
    assert out["TELEFONO_CONTACTO"] == PII_MARKER
    assert stats["nombre"] == 1
    assert stats["TELEFONO_CONTACTO"] == 1
    assert "CLAVE_COMPUESTA" not in stats
    _assert_no_partial(out)


def test_pii_stats_attached_to_payload():
    rows, stats = mask_records_with_stats(
        [
            {"nombre": "Ana", "codigo": "VI-007-006-001-00C"},
            {"nombre": "Luis", "codigo": "VI-007-006-001-00D"},
        ]
    )
    payload = attach_pii_stats({"filas": rows, "total": 2}, stats)
    assert payload[PII_STATS_KEY]["nombre"] == 2
    assert rows[0]["codigo"] == "VI-007-006-001-00C"


def test_connector_sareb_shaped_row():
    out = mask_record(
        {
            "ID_SAREB": "6674",
            "CLAVE_COMPUESTA": _CODE,
            "RESERVADO": False,
            "nombre": "Ana",
        }
    )
    assert out["ID_SAREB"] == "6674"
    assert out["CLAVE_COMPUESTA"] == _CODE
    assert out["nombre"] == PII_MARKER
    _assert_no_partial(out)


def test_connector_prinex_shaped_row():
    out = mask_record(
        {
            "Id_Inmueble_PRINEX": "VI-007-006-001-00C",
            "IdContrato": "CT-000-888-144-99",
            "telefono": "600123456",
            "e_mail": "inquilino@correo.es",
        }
    )
    assert out["Id_Inmueble_PRINEX"] == "VI-007-006-001-00C"
    assert out["IdContrato"] == "CT-000-888-144-99"
    assert out["telefono"] == PII_MARKER
    assert out["e_mail"] == PII_MARKER
    _assert_no_partial(out)


def test_connector_gdp_ocupacion_shaped_row():
    out = mask_record(
        {
            "ID_PRINEX": "VI-007-006-001-00C",
            "NOMBRE": "Ana",
            "PRIMER_APELLIDO": "García",
            "OBSERVACIONES_VISITA": "llamar al 600123456",
            "NUMERO_FINCA_REGISTRAL": "12345",
        }
    )
    assert out["ID_PRINEX"] == "VI-007-006-001-00C"
    assert out["NUMERO_FINCA_REGISTRAL"] == "12345"
    assert out["NOMBRE"] == PII_MARKER
    assert out["PRIMER_APELLIDO"] == PII_MARKER
    assert out["OBSERVACIONES_VISITA"] == PII_MARKER
    _assert_no_partial(out)


def test_connector_sae_judicial_shaped_row():
    out = mask_record(
        {
            "IDExpediente": "EXP-2024-004888",
            "IDPrinex": "VI-007-006-001-00C",
            "Observaciones": "contactar al 612345678",
            "procurador": "Luis Pérez",
            "RefCatastral": "1234567VK3516N0001AB",
        }
    )
    assert out["IDExpediente"] == "EXP-2024-004888"
    assert out["IDPrinex"] == "VI-007-006-001-00C"
    assert out["RefCatastral"] == "1234567VK3516N0001AB"
    assert out["Observaciones"] == PII_MARKER
    assert out["procurador"] == PII_MARKER
    _assert_no_partial(out)


def test_connector_activos_newmmt_shaped_row():
    out = mask_record(
        {
            "Codigo": "VI-007-006-001-00C",
            "Direccion": "Calle Mayor 1",
            "ReferenciaCatastral": "1234567VK3516N0001AB",
            "OBSERVACIONES": "tel 600123456",
        }
    )
    assert out["Codigo"] == "VI-007-006-001-00C"
    assert out["Direccion"] == "Calle Mayor 1"
    assert out["ReferenciaCatastral"] == "1234567VK3516N0001AB"
    assert out["OBSERVACIONES"] == PII_MARKER
    _assert_no_partial(out)


def test_sareb_datos_basicos_keeps_code_columns(monkeypatch):
    from shared.queries import sareb

    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)

    def _fake_fetch(database, sql, params=()):
        return [
            {
                "CODIGO_INMUEBLE_COMPLETO": "CH-000-042-043-722",
                "CLAVE_COMPUESTA": _CODE,
                "CODIGO_PROMOCION": "000-042-888",
                "nombre": "Ana",
            }
        ]

    monkeypatch.setattr(sareb, "fetch_all", _fake_fetch)
    out = sareb.datos_basicos_inmueble("CH-000-042-043-722")
    fila = out["filas"][0]
    assert fila["CLAVE_COMPUESTA"] == _CODE
    assert fila["CODIGO_PROMOCION"] == "000-042-888"
    assert fila["nombre"] == PII_MARKER
    assert out[PII_STATS_KEY]["nombre"] == 1
    assert "CLAVE_COMPUESTA" not in out[PII_STATS_KEY]
    _assert_no_partial(fila)


def test_prinex_query_attaches_stats(monkeypatch):
    from shared.queries import prinex

    monkeypatch.setattr(prinex, "database_exists", lambda _name: True)
    monkeypatch.setattr(prinex, "table_exists", lambda *_a: False)
    monkeypatch.setattr(
        prinex,
        "first_match_by_sources",
        lambda *_a, **_k: {
            "schema": "dbo",
            "table": "FACTIVOS",
            "column": "Codigo",
            "row": {
                "Codigo": "VI-007-006-001-00C",
                "telefono": "600123456",
                "CLAVE_EXTERNA": _CODE,
            },
        },
    )
    out = prinex.get_cartera_activo("VI-007-006-001-00C")
    cartera = (out["carteras"]["aliseda"]["cartera"] or {})["cartera"]
    assert cartera["Codigo"] == "VI-007-006-001-00C"
    assert cartera["CLAVE_EXTERNA"] == _CODE
    assert cartera["telefono"] == PII_MARKER
    assert out[PII_STATS_KEY]["telefono"] >= 1


def test_gdp_ocupantes_attaches_stats(monkeypatch):
    from shared.queries import gdp

    monkeypatch.setattr(gdp, "table_exists", lambda *_a: True)
    monkeypatch.setattr(
        gdp,
        "fetch_all",
        lambda *_a, **_k: [
            {
                "ID_POSESION": 1,
                "NOMBRE": "Ana",
                "PRIMER_APELLIDO": "García",
                "SEGUNDO_APELLIDO": None,
                "FECHA_NACIMIENTO": None,
                "OCUPANTE_PRINCIPAL": True,
                "FECHA_BAJA": None,
                "ID_PRINEX": "VI-007-006-001-00C",
            }
        ],
    )
    out = gdp._fetch_ocupantes("ALS_GDP", "VI-007-006-001-00C", "%", "%")
    assert out["ocupantes"][0]["NOMBRE"] == PII_MARKER
    assert out["ocupantes"][0]["ID_PRINEX"] == "VI-007-006-001-00C"
    assert out[PII_STATS_KEY]["NOMBRE"] == 1


def test_sae_expediente_code_and_stats():
    from shared.queries import sae

    summary = sae._summarize_expediente(
        {
            "IDExpediente": "EXP-2024-004888",
            "IDPrinex": "VI-007-006-001-00C",
            "Observaciones": "llamar al 600123456",
            "DesProcurador": "Luis Pérez",
            "RefCatastral": "1234567VK3516N0001AB",
        }
    )
    rows, stats = mask_records_with_stats([summary])
    assert rows[0]["IDExpediente"] == "EXP-2024-004888"
    assert rows[0]["IDPrinex"] == "VI-007-006-001-00C"
    assert rows[0]["Observaciones"] == PII_MARKER
    assert rows[0]["procurador"] == PII_MARKER
    assert stats["Observaciones"] == 1
    assert stats["procurador"] == 1
