"""Tests del compositor híbrido (content_blocks)."""
from __future__ import annotations

from app.services.response_composer import compose_content_blocks


class _Agent:
    def __init__(self, mode: str = "hybrid", tools: list[str] | None = None):
        self.response_config = {"mode": mode}
        if tools is not None:
            self.response_config["presentation_tools"] = tools


def test_compose_judicial_list_from_mcp_payload():
    payload = {
        "ok": True,
        "data": {
            "count": 15,
            "expedientes_muestra": [
                {"Descripcion": "Ejecución hipotecaria", "FechaAlta": "2020-01-01"},
            ],
        },
    }
    blocks = compose_content_blocks(_Agent(), [("list_expedientes_sae", payload)])
    assert len(blocks) == 1
    assert blocks[0]["title"] == "Datos judiciales"
    assert blocks[0]["rows"][0]["value"] == "15"
    assert "Ejecución hipotecaria" in blocks[0]["bullets"][0]


def test_compose_dossier_sections():
    payload = {
        "ok": True,
        "data": {
            "bloques": {
                "informacion_propiedad": {
                    "datos_generales": {
                        "ID_PRINEX": "VI-007-006-001-00C",
                        "NOMBRE_VIA": "José Echegaray",
                        "NUMERO": "7",
                    },
                    "posesion_resumen": {"estado_posesion": "Ocupado"},
                },
                "datos_judiciales": {"count": 15, "expedientes_muestra": [{"Descripcion": "Exp 1"}]},
            }
        },
    }
    blocks = compose_content_blocks(_Agent(), [("get_asset_full_dossier", payload)])
    titles = {b["title"] for b in blocks}
    assert "Información sobre la propiedad" in titles
    assert "Datos judiciales" in titles


def test_prose_mode_returns_empty_blocks():
    payload = {"ok": True, "data": {"count": 5}}
    blocks = compose_content_blocks(_Agent(mode="prose"), [("list_expedientes_sae", payload)])
    assert blocks == []


def test_dossier_supersedes_judicial_duplicate():
    judicial = {"ok": True, "data": {"count": 15, "expedientes_muestra": [{"Descripcion": "Solo judicial"}]}}
    dossier = {
        "ok": True,
        "data": {
            "bloques": {
                "datos_judiciales": {"count": 15, "expedientes_muestra": [{"Descripcion": "Desde dossier"}]},
            }
        },
    }
    blocks = compose_content_blocks(
        _Agent(),
        [
            ("list_expedientes_sae", judicial),
            ("get_asset_full_dossier", dossier),
        ],
    )
    judicial_titles = [b["title"] for b in blocks if b["title"] == "Datos judiciales"]
    assert len(judicial_titles) == 1


def test_judicial_bullets_capped_at_five_with_overflow():
    exps = [{"Descripcion": f"Exp {i}", "FechaAlta": f"202{i}-01-01"} for i in range(15)]
    payload = {"ok": True, "data": {"count": 15, "expedientes": exps}}
    blocks = compose_content_blocks(_Agent(), [("list_expedientes_sae", payload)])
    bullets = blocks[0]["bullets"]
    assert len(bullets) == 6  # 5 + overflow line
    assert "10 expediente(s) más" in bullets[-1]
