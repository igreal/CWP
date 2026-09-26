"""Escenarios golden del compositor (CA conversacional simplificado)."""
from __future__ import annotations

from app.services.response_composer import compose_content_blocks


class _Agent:
    response_config = {"mode": "hybrid"}


def test_golden_judicial_turn():
    payload = {
        "ok": True,
        "data": {
            "count": 15,
            "tiene_expedientes": True,
            "expedientes_muestra": [
                {
                    "Descripcion": "Ejecución hipotecaria",
                    "fase": "Vista oral",
                    "juzgado": "JPI 1 Madrid",
                    "FechaAlta": "2019-03-01",
                }
            ],
        },
    }
    blocks = compose_content_blocks(_Agent(), [("list_expedientes_sae", payload)])
    assert blocks[0]["rows"][0]["value"] == "15"
    assert "Ejecución hipotecaria" in blocks[0]["bullets"][0]
    assert "Vista oral" in blocks[0]["bullets"][0]


def test_golden_occupancy_reports():
    payload = {
        "ok": True,
        "data": {
            "ultima_observacion": "Ocupación confirmada en visita",
            "ultimo_informe": {"FECHA_INFORME": "2024-06-01", "OBSERVACIONES": "2 familias"},
            "informes": [],
        },
    }
    blocks = compose_content_blocks(_Agent(), [("get_occupancy_reports", payload)])
    assert blocks[0]["title"] == "Informes de ocupación"
    assert any("Ocupación confirmada" in b for b in blocks[0].get("bullets", []))


def test_golden_full_dossier_minimal():
    payload = {
        "ok": True,
        "data": {
            "bloques": {
                "informacion_propiedad": {
                    "datos_generales": {"ID_PRINEX": "VI-007", "NOMBRE_VIA": "Test"},
                },
            }
        },
    }
    blocks = compose_content_blocks(_Agent(), [("get_asset_full_dossier", payload)])
    assert any(b["title"] == "Información sobre la propiedad" for b in blocks)


def test_golden_ficha_activo_keeps_prinex_and_address():
    payload = {
        "ok": True,
        "data": {
            "ficha": {
                "ID_PRINEX": "VI-007-006-001-00C",
                "NOMBRE_VIA": "José Echegaray",
                "NUMERO": "7",
                "CODIGO_POSTAL": "15006",
                "SUPERFICIE": "82.5",
                "REFERENCIA_CATASTRAL": "15006A00100001",
            }
        },
    }
    blocks = compose_content_blocks(_Agent(), [("get_ficha_activo", payload)])
    assert blocks[0]["title"] == "Datos del activo"
    values = {row["value"] for row in blocks[0]["rows"]}
    assert "VI-007-006-001-00C" in values
    assert "José Echegaray" in values
    assert "15006" in values


def test_golden_possession_status():
    payload = {
        "ok": True,
        "data": {
            "posesion": {
                "DESC_ESTADO_POSESION": "Ocupado",
                "NUM_OCUPANTES_TOTALES": 4,
                "NUMERO_FAMILIAS": 2,
                "FECHA_ENTRADA": "2021-04-10",
                "DESC_ESTADO_NEGOCIACION": "En curso",
            }
        },
    }
    blocks = compose_content_blocks(_Agent(), [("get_possession_status", payload)])
    assert blocks[0]["title"] == "Estado de posesión"
    values = {row["value"] for row in blocks[0]["rows"]}
    assert "Ocupado" in values
    assert "4" in values


def test_golden_search_activos_has_no_card():
    """La búsqueda geográfica no tiene renderer; la prosa del LLM es la respuesta."""
    payload = {
        "ok": True,
        "data": {
            "total": 12,
            "activos": [{"ID_PRINEX": "VI-001", "provincia": "VALLADOLID"}],
        },
    }
    blocks = compose_content_blocks(_Agent(), [("search_activos", payload)])
    assert blocks == []


def test_golden_asset_general_same_template_as_ficha():
    payload = {
        "ok": True,
        "data": {"ficha": {"ID_PRINEX": "796-404", "NOMBRE_VIA": "Mayor"}},
    }
    blocks = compose_content_blocks(_Agent(), [("get_asset_general", payload)])
    assert blocks[0]["title"] == "Datos del activo"
    assert any(row["value"] == "796-404" for row in blocks[0]["rows"])
