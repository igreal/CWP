"""Formato del dump de agente: no necesita SQL Server."""
from __future__ import annotations

from types import SimpleNamespace

from app.services.agent_bundle_export import (
    bundle_content_disposition,
    bundle_download_filename,
    format_agent_bundle,
    _is_text_path,
    _walk_knowledge_files,
)
from app.services.knowledge_storage import MemoryKnowledgeStorage


def _snapshot(**overrides):
    data = dict(
        slug="de-vays",
        name="DE-VAyS",
        icon="📋",
        type="own",
        mode="reactive",
        status="prototipo",
        enabled=True,
        owner="ana@x.com",
        owner_user_id="u1",
        alcance=["ocupacion"],
        routing_users=[],
        mission="Misión de ensayo para dump.",
        reglas=["Regla A del agente"],
        response_config={"mode": "html"},
        trigger_config=None,
        checkpoint_config={"type": "autonomous"},
        knowledge_grants=[
            SimpleNamespace(area_slug="legal", area_name="Legal", access_level="read")
        ],
        mcp_grants=[],
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def test_bundle_filename_uses_slug():
    assert bundle_download_filename("de-vays") == "agente-de-vays-configuracion.txt"


def test_bundle_content_disposition_ascii_fallback():
    header = bundle_content_disposition("agente-de-vays-configuracion.txt")
    assert 'filename="agente-de-vays-configuracion.txt"' in header
    assert "filename*=UTF-8''" in header


def test_is_text_path():
    assert _is_text_path("legal/README.md")
    assert _is_text_path("legal/datos.csv")
    assert not _is_text_path("legal/plantilla.xlsx")


def test_walk_nested_knowledge_files():
    storage = MemoryKnowledgeStorage()
    storage.save("legal/README.md", b"# Legal")
    storage.save("legal/sub/criterio.md", b"criterio")
    files = _walk_knowledge_files(storage, "legal/")
    assert [f.path for f in files] == ["legal/README.md", "legal/sub/criterio.md"]


def test_format_bundle_includes_agent_skill_and_knowledge_text():
    storage = MemoryKnowledgeStorage()
    storage.save("legal/README.md", b"# Indice\n\nCriterio de ensayo.\n")
    storage.save("legal/plantilla.xlsx", b"PK\x03\x04binario")

    text = format_agent_bundle(
        snapshot=_snapshot(),
        access=[{"principal_type": "role", "principal_label": "operador", "level": "use", "principal_id": "r1"}],
        skill_payloads=[
            {
                "slug": "sk1_perimetro",
                "name": "Skill bundle",
                "version": "v1",
                "status": "prototipo",
                "area_path": "vays/",
                "area_name": "VAyS",
                "owner": None,
                "summary": "Resumen de skill de ensayo",
                "description": "Descripción larga de la skill.",
                "flujo": ["Leer plantilla", "Cruzar con stock"],
                "reglas": ["No inventar filas"],
                "done_when": {"product_exts": [".xlsx"]},
                "required_tools": ["excel_rango"],
                "guardrails": [],
            }
        ],
        knowledge_grants=[
            {
                "area_slug": "legal",
                "area_name": "Legal",
                "access_level": "read",
                "path_prefix": "legal/",
            }
        ],
        storage=storage,
        generated="2026-09-17T12:00:00Z",
    )

    assert "KIRIL_AGENT_BUNDLE v1" in text
    assert "generado: 2026-09-17T12:00:00Z" in text
    assert "Misión de ensayo para dump." in text
    assert "Regla A del agente" in text
    assert "sk1_perimetro" in text
    assert "Skill bundle" in text
    assert "Leer plantilla" in text
    assert "excel_rango" in text
    assert "Criterio de ensayo." in text
    assert "legal/README.md" in text
    assert "legal/plantilla.xlsx" in text
    assert "[binario]" in text
    assert "PK" not in text
    assert "operador" in text
    assert "SECCIÓN: SKILLS" in text
    assert "SECCIÓN: KNOWLEDGE" in text
    assert "llm_deployment: (plataforma)" in text
    assert "FIN KIRIL_AGENT_BUNDLE" in text
