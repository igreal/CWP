"""Resume del resultado de una tool: ok/error/artefacto, sin payload de negocio."""
import json
from types import SimpleNamespace

from app.services import agent_run_engine
from app.services.mcp_artifacts import ARTIFACT_KEY, CONTENT_B64_KEY
from app.services.pii_policy import PII_MARKER_TEXT
from app.services.mcp_artifacts import filter_filas
from app.services.tool_result_trace import audit_tool_detail, summarize_tool_result


class _FakeStep:
    def __init__(self, kind, title, detail):
        self.kind = kind
        self.title = title
        self.detail = detail
        self.seq = 3


def _record(monkeypatch, *, name: str, content: str, extra=None, audit_action=None):
    captured: dict = {}

    def fake_add_step(db, run, kind, title, detail=None):
        captured["step"] = _FakeStep(kind, title, detail)
        return captured["step"]

    def fake_audit(*_args, **kwargs):
        captured["audit"] = kwargs

    monkeypatch.setattr(agent_run_engine, "add_step", fake_add_step)
    monkeypatch.setattr(agent_run_engine, "audit_run", fake_audit)
    step = agent_run_engine._record_tool_step(
        SimpleNamespace(),
        SimpleNamespace(),
        name=name,
        title=f"escritura interna · {name}",
        content=content,
        duration_ms=15,
        extra_detail=extra or {"write": True, "args": {"hojas_json": "[]"}},
        audit_action=audit_action,
        actor_label="Agente Ciclo",
    )
    return step, captured


def test_filter_filas_cwp_and_trace_counts():
    filas = []
    for codigo in ["PK-001", "PK-002", "PK-003", "PK-004", "PK-005"]:
        filas.append({"CODIGO_INMUEBLE_COMPLETO": codigo, "SOCIEDAD": "SAREB S.A."})
        filas.append({"CODIGO_INMUEBLE_COMPLETO": codigo, "SOCIEDAD": "SOCIEDAD NO INVENTARIABLE"})
    kept = filter_filas(filas, {"SOCIEDAD": "SAREB S.A."})
    assert len(filas) == 10
    assert len(kept) == 5
    assert {row["SOCIEDAD"] for row in kept} == {"SAREB S.A."}


def test_summarize_keeps_filtro_and_counts_not_rows():
    content = json.dumps({
        "ok": True,
        "data": {
            "ok": True,
            "referencias": [{
                "hoja": "PS",
                "desde": "paso:10",
                "filtro": {"SOCIEDAD": "SAREB S.A."},
                "filas_entrada": 10,
                "filas_salida": 5,
            }],
            "filas": [{"CODIGO_INMUEBLE_COMPLETO": "PK-000-042-044-046"}],
        },
    })
    out = summarize_tool_result(content)
    assert out["referencias"][0]["filtro"] == {"SOCIEDAD": "SAREB S.A."}
    assert out["referencias"][0]["filas_entrada"] == 10
    assert out["referencias"][0]["filas_salida"] == 5
    dumped = json.dumps(out)
    assert '"filas"' not in dumped
    assert "PK-000-042-044-046" not in dumped


def test_summarize_ok_true_keeps_artifact_and_duration():
    content = json.dumps({
        "ok": True,
        "server": "utils",
        "tool": "excel_escribir",
        "data": {
            "ok": True,
            "nombre": "tubo.xlsx",
            "filas": [{"activo": "A-1"}] * 50,
            CONTENT_B64_KEY: "UEsA" * 200,
            "fichero": {"file_id": "f-1", "nombre": "tubo.xlsx"},
            ARTIFACT_KEY: {CONTENT_B64_KEY: "NOPE", "filename": "oculto.xlsx"},
        },
    })
    out = summarize_tool_result(content, duration_ms=42)
    assert out["ok"] is True
    assert "error" not in out
    assert out["duration_ms"] == 42
    assert out["artifact"] == {"nombre": "tubo.xlsx", "file_id": "f-1"}
    dumped = json.dumps(out)
    assert CONTENT_B64_KEY not in dumped
    assert ARTIFACT_KEY not in dumped
    assert "filas" not in dumped
    assert audit_tool_detail("excel_escribir", out) == "excel_escribir · ok"


def test_summarize_ok_false_uses_inner_data_not_transport_ok():
    """excel_escribir falló: el wrapper MCP trae ok:true; el data.ok es false."""
    content = json.dumps({
        "ok": True,
        "server": "utils",
        "tool": "excel_escribir",
        "data": {
            "ok": False,
            "error": "hojas_json debe ser una lista JSON",
            "filas": [{"email": "rosa@cognitionworkers.com", "dni": "12345678Z"}],
            CONTENT_B64_KEY: "LEAK",
        },
    })
    out = summarize_tool_result(content, duration_ms=7)
    assert out["ok"] is False
    assert out["error"] == "hojas_json debe ser una lista JSON"
    assert out["duration_ms"] == 7
    assert "artifact" not in out
    dumped = json.dumps(out)
    assert CONTENT_B64_KEY not in dumped
    assert "rosa@cognitionworkers.com" not in dumped
    assert "12345678Z" not in dumped
    assert "filas" not in dumped
    assert audit_tool_detail("excel_escribir", out) == (
        "excel_escribir · ERROR: hojas_json debe ser una lista JSON"
    )


def test_summarize_sanitizes_error_and_masks_pii():
    content = json.dumps({
        "ok": False,
        "error": "<script>x</script> fallo para 12345678Z y 600111222",
    })
    out = summarize_tool_result(content)
    assert out["ok"] is False
    assert "<script>" not in out["error"]
    assert PII_MARKER_TEXT in out["error"]
    assert "12345678Z" not in out["error"]


def test_summarize_keeps_rejected_identifier_that_looked_like_a_tag():
    """<marcador> desaparecía al sanear; el valor citado (‹ ›) tiene que quedar."""
    eaten = summarize_tool_result(json.dumps({
        "ok": False,
        "error": "Identificadores no válidos (codigo_inmueble): <PENDIENTE_BUCKET>",
    }))
    assert "PENDIENTE_BUCKET" not in (eaten.get("error") or "")
    out = summarize_tool_result(json.dumps({
        "ok": False,
        "error": "Identificadores no válidos (codigo_inmueble): «‹PENDIENTE_BUCKET›»",
    }))
    assert out["ok"] is False
    assert "PENDIENTE_BUCKET" in out["error"]


def test_summarize_without_ok_is_true_if_no_exception():
    out = summarize_tool_result(json.dumps({"hojas": ["A"]}), duration_ms=1)
    assert out["ok"] is True
    assert "error" not in out


def test_summarize_keeps_counts_from_inner_data_not_transport():
    """query_bucket_vays: el ok del envoltorio MCP no es el de la tool."""
    missing = [f"id-{i}" for i in range(40)]
    content = json.dumps({
        "ok": True,
        "server": "sareb",
        "tool": "query_bucket_vays",
        "data": {
            "ok": True,
            "total": 0,
            "ids_pedidos": 63,
            "sin_resultado": missing,
            "warning": "balance con foto de hace 30 h",
            "filas": [{"ID_SAREB": "NO"}],
        },
    })
    out = summarize_tool_result(content, duration_ms=12)
    assert out["ok"] is True
    assert out["total"] == 0
    assert out["ids_pedidos"] == 63
    assert out["sin_resultado_total"] == 40
    assert len(out["sin_resultado"]) == 30
    assert out["warning"] == "balance con foto de hace 30 h"
    assert "filas" not in json.dumps(out)


def test_record_tool_step_ok_true_and_ok_false(monkeypatch):
    """Los dos caminos que debe ver la interfaz: ok y ERROR, sin payload."""
    ok_content = json.dumps({
        "ok": True,
        "data": {"ok": True, "fichero": {"file_id": "f-1", "nombre": "tubo.xlsx"}, "content_base64": "LEAK"},
    })
    step_ok, cap_ok = _record(
        monkeypatch, name="excel_escribir", content=ok_content,
        audit_action="ciclo · tool de escritura interna",
    )
    assert step_ok.title == "escritura interna · excel_escribir"
    assert step_ok.detail["ok"] is True
    assert step_ok.detail["artifact"]["nombre"] == "tubo.xlsx"
    assert step_ok.detail["duration_ms"] == 15
    assert "content_base64" not in json.dumps(step_ok.detail)
    assert cap_ok["audit"]["detail"] == "excel_escribir · ok"
    assert cap_ok["audit"]["result"] == "OK"

    fail_content = json.dumps({
        "ok": True,
        "data": {
            "ok": False,
            "error": "hojas_json debe ser una lista JSON",
            "filas": [{"dni": "12345678Z"}],
            "content_base64": "LEAK",
        },
    })
    step_fail, cap_fail = _record(
        monkeypatch, name="excel_escribir", content=fail_content,
        audit_action="ciclo · tool de escritura interna",
    )
    assert step_fail.title == "tool fallida: excel_escribir"
    assert step_fail.detail["ok"] is False
    assert step_fail.detail["error"] == "hojas_json debe ser una lista JSON"
    assert "artifact" not in step_fail.detail
    assert "content_base64" not in json.dumps(step_fail.detail)
    assert "12345678Z" not in json.dumps(step_fail.detail)
    assert cap_fail["audit"]["detail"] == "excel_escribir · ERROR: hojas_json debe ser una lista JSON"
    assert cap_fail["audit"]["result"] == "Error"
