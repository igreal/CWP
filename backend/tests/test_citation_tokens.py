"""Extracción de citas: sin base de datos."""
from types import SimpleNamespace

from app.services.citation_guard import claimed_tokens, control_human_text, extract_tokens, tokens_in_text
from app.services.mcp_artifacts import apply_cruzar, parse_cruzar
from app.services.platform_catalog_service import filter_runtime_skills


def test_claimed_tokens_keep_identifiers_and_drop_noise():
    text = (
        "Fecha 2026-09-01. Hay 63 activos y 5 de 5 revisados. "
        "Importe 12.500 €. El registro 6674 está en el perímetro."
    )
    tokens = claimed_tokens(text)
    assert "6674" in tokens
    assert "2026" not in tokens
    assert "63" not in tokens


def test_tokens_include_compound_codes_without_guessing_format():
    text = "El código AA-000-042-895-155 está en el resultado; AA-000-042-042-895-155 no."
    assert "AA-000-042-895-155" in tokens_in_text(text)
    assert "AA-000-042-042-895-155" in extract_tokens(text)
    assert "AA-000-042-895-155" in claimed_tokens("Revisé AA-000-042-895-155 en el perímetro.")
    assert claimed_tokens("AA-000-042-042-895-155 no consta en el perímetro.") == []


def test_claimed_tokens_allow_honest_absence():
    text = "El identificador 1054885 no consta en el perímetro consultado."
    assert claimed_tokens(text) == []


def test_year_month_is_not_an_identifier():
    """Un mes de referencia en un prompt (2026-09, 09/2026) es fecha, no código."""
    prompt = "Indica el mes de referencia de la revisión (por ejemplo, `2026-09`)."
    assert claimed_tokens(prompt) == []
    assert tokens_in_text(prompt) == []
    assert claimed_tokens("Revisión de 09/2026 sobre la lista aportada.") == []
    # Un entero de 4-9 dígitos fuera de un año-mes sigue siendo identificador.
    assert "6674" in claimed_tokens("Mes 2026-09: el registro 6674 está ocupado.")


def test_date_placeholders_are_not_identifiers():
    prompt = (
        "Indica la fecha de corte en formato YYYY-MM-DD o dd/mm/aaaa "
        "(también vale DD/MM/YYYY)."
    )
    assert claimed_tokens(prompt) == []
    assert tokens_in_text(prompt) == []
    assert "YYYY-MM-DD" not in extract_tokens(prompt)
    assert claimed_tokens("Fecha real 2026-08-14 y placeholder YYYY-MM-DD.") == []


def test_runtime_skills_ordered_by_sk_slug():
    skills = [
        SimpleNamespace(slug="vays_sk3_tubo", name="Tubo", status="publicado"),
        SimpleNamespace(slug="sk1_entrada", name="Entrada", status="publicado"),
        SimpleNamespace(slug="vays_sk2_paradas", name="Paradas", status="publicado"),
        SimpleNamespace(slug="borrador_x", name="No", status="borrador"),
    ]
    ordered = filter_runtime_skills(skills)
    assert [s.slug for s in ordered] == [
        "sk1_entrada",
        "vays_sk2_paradas",
        "vays_sk3_tubo",
    ]


def test_aportacion_xlsx_is_not_work_excel():
    from app.services.cycle_briefing import aportacion_excel_keys, infer_phase

    run = SimpleNamespace(context={
        "excel_perimetro": {
            "nombre": "20260904_Anexo1.xlsx",
            "file_id": "f-anexo",
            "kind": "aportacion",
        },
    })
    assert aportacion_excel_keys(run) == ["excel_perimetro"]
    agent = SimpleNamespace(skills=[
        SimpleNamespace(
            slug="sk1_entrada", name="Entrada", status="publicado",
            done_when={"product_ext": [".xlsx"]},
        ),
        SimpleNamespace(slug="vays_sk2_paradas", name="Paradas", status="publicado", done_when={}),
        SimpleNamespace(slug="vays_sk3_tubo", name="Tubo", status="publicado", done_when={}),
    ])
    phase = infer_phase(agent, product_exts=set(), present_keys=["reservados_ok"])
    assert phase["done"] is None
    assert phase["next"] == "SK1"


def test_infer_phase_by_keys_without_dsl():
    from app.services.cycle_briefing import infer_phase

    agent = SimpleNamespace(skills=[
        SimpleNamespace(
            slug="sk1_entrada", name="Entrada", status="publicado",
            done_when={"product_ext": [".xlsx"]},
        ),
        SimpleNamespace(
            slug="vays_sk2_paradas", name="Paradas", status="publicado",
            done_when={"context_keys": ["reservados_ok", "fecha_confirmada"]},
        ),
        SimpleNamespace(slug="vays_sk3_tubo", name="Tubo", status="publicado", done_when={}),
    ])
    assert infer_phase(agent, product_exts=set(), present_keys=["reservados_ok"])["next"] == "SK1"
    mid = infer_phase(
        agent, product_exts={".xlsx"}, present_keys=["reservados_ok"],
    )
    assert mid["done"] == "SK1"
    assert mid["next"] == "SK2"
    done = infer_phase(
        agent, product_exts={".xlsx"},
        present_keys=["reservados_ok", "fecha_confirmada"],
    )
    assert done["done"] == "SK2"
    assert done["next"] == "SK3"


def test_apply_cruzar_left_join_without_db():
    left = [
        {"ID_IZQ": "1", "NOMBRE": "A"},
        {"ID_IZQ": "2", "NOMBRE": "B"},
        {"ID_IZQ": "9", "NOMBRE": "Z"},
    ]
    right = [
        {"ID_DER": "1", "COL_A": "alfa", "RUIDO": "x"},
        {"ID_DER": "2", "COL_A": "beta", "RUIDO": "x"},
    ]
    spec = parse_cruzar({
        "desde": "paso:12",
        "clave_izq": "ID_IZQ",
        "clave_der": "ID_DER",
        "traer": ["COL_A"],
    })
    out = apply_cruzar(left, right, spec)
    assert [row["COL_A"] for row in out] == ["alfa", "beta", None]


def test_knowledge_short_name_resolves_unique_kn(monkeypatch):
    from app.core.config import settings
    from app.services.knowledge_storage import get_knowledge_storage, reset_knowledge_storage
    from app.services.knowledge_tools import resolve_short_knowledge_path

    monkeypatch.setattr(settings, "KNOWLEDGE_BACKEND", "memory")
    reset_knowledge_storage()
    storage = get_knowledge_storage()
    storage.save("vays/KN4_plantillas-nomenclaturas.md", b"plantilla")
    storage.save("vays/KN10_politica-agentes.md", b"politica")
    path, _ = resolve_short_knowledge_path("vays/KN4.md")
    assert path == "vays/KN4_plantillas-nomenclaturas.md"
    miss, candidates = resolve_short_knowledge_path("vays/KN1.md")
    assert miss == "vays/KN1.md"
    assert "vays/KN10_politica-agentes.md" not in candidates
    reset_knowledge_storage()


def test_control_human_text_covers_named_tools():
    assert "revisa 6674" in control_human_text(
        "solicitar_aprobacion",
        {"titulo": "VB", "contexto": "revisa 6674"},
    )
    assert "cierre 6674" in control_human_text(
        "finalizar_ciclo", {"resumen": "cierre 6674"},
    )
    assert "pide 6674" in control_human_text(
        "solicitar_datos",
        {"peticiones": [{"key": "x", "prompt": "pide 6674"}]},
    )
    assert "escala 6674" in control_human_text("escalar", {"motivo": "escala 6674"})
