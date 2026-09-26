"""Base de conocimiento en Blob: rutas, almacén, ACL por áreas y tools del agente."""
import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.agent import Agent
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea
from app.models.knowledge_doc import KnowledgeDoc
from app.services.knowledge_access import (
    KnowledgeAccess,
    KnowledgeAreaGrant,
    combine_knowledge_access,
    resolve_agent_knowledge_access,
)
from app.services.knowledge_storage import (
    KnowledgePathError,
    MemoryKnowledgeStorage,
    folder_prefix,
    get_knowledge_storage,
    normalize_knowledge_path,
    reset_knowledge_storage,
)
from app.services.knowledge_tools import (
    KNOWLEDGE_ESCRIBIR,
    KNOWLEDGE_LEER,
    KNOWLEDGE_LISTAR,
    build_knowledge_tool_schemas,
    execute_knowledge_tool,
    knowledge_prompt_section,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def memory_storage(monkeypatch):
    monkeypatch.setattr(settings, "KNOWLEDGE_BACKEND", "memory")
    reset_knowledge_storage()
    yield
    reset_knowledge_storage()


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _access(*grants: KnowledgeAreaGrant) -> KnowledgeAccess:
    return KnowledgeAccess(areas={g.slug: g for g in grants})


def _legal(level: str = "read") -> KnowledgeAreaGrant:
    return KnowledgeAreaGrant(
        slug="legal",
        name="Legal",
        path_prefix="legal/",
        description="Criterios jurídicos",
        level=level,
    )


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------


def test_normalize_path_basico():
    assert normalize_knowledge_path(" legal/criterios.md ") == "legal/criterios.md"
    assert normalize_knowledge_path("legal\\plantillas\\x.docx") == "legal/plantillas/x.docx"
    assert normalize_knowledge_path("/legal//doc.md") == "legal/doc.md"
    assert folder_prefix("legal") == "legal/"
    assert folder_prefix("") == ""


@pytest.mark.parametrize("bad", ["../secreto.md", "legal/../otra/x.md", "a/./b", "\x01x"])
def test_normalize_path_rechaza_traversal(bad):
    with pytest.raises(KnowledgePathError):
        normalize_knowledge_path(bad)


# ---------------------------------------------------------------------------
# Almacén en memoria
# ---------------------------------------------------------------------------


def test_memory_storage_lista_carpetas_y_ficheros():
    storage = MemoryKnowledgeStorage()
    storage.save("legal/README.md", b"indice")
    storage.save("legal/criterios.md", b"criterios")
    storage.save("legal/plantillas/burofax.docx", b"bin")
    entries = storage.list("legal/")
    names = [(e.name, e.is_folder) for e in entries]
    assert ("plantillas", True) in names
    assert ("README.md", False) in names
    assert ("criterios.md", False) in names
    # El contenido de subcarpetas no aparece en el nivel superior.
    assert not any(e.name == "burofax.docx" for e in entries)


# ---------------------------------------------------------------------------
# ACL
# ---------------------------------------------------------------------------


def test_access_prefijos_y_niveles():
    access = _access(_legal("read"))
    assert access.can_read("legal/criterios.md")
    assert access.can_read("legal/")
    assert not access.can_read("comercial/x.md")
    assert not access.can_write("legal/criterios.md")
    assert _access(_legal("write")).can_write("legal/criterios.md")


def test_combine_es_interseccion_con_nivel_minimo():
    agent = _access(_legal("write"))
    user_read = _access(_legal("read"))
    combined = combine_knowledge_access(agent, user_read)
    assert combined.can_read("legal/x.md")
    assert not combined.can_write("legal/x.md")

    # Área no concedida al usuario: desaparece (fail-closed).
    empty = combine_knowledge_access(agent, KnowledgeAccess())
    assert not empty
    assert not empty.can_read("legal/x.md")


def test_resolve_agent_access_desde_grants(db):
    tag = uuid4().hex[:8]
    area = KnowledgeArea(
        slug=f"legal_{tag}", name="Legal", path_prefix=f"legal_{tag}/", description="x"
    )
    agent = Agent(slug=f"agente_k_{tag}", name="Agente K", enabled=True)
    db.add_all([area, agent])
    db.flush()
    db.add(AgentKnowledgeGrant(agent_id=agent.id, area_id=area.id, access_level="write"))
    db.flush()
    loaded = (
        db.query(Agent)
        .options(joinedload(Agent.knowledge_grants).joinedload(AgentKnowledgeGrant.area))
        .filter(Agent.id == agent.id)
        .first()
    )
    access = resolve_agent_knowledge_access(loaded)
    assert access.can_write(f"legal_{tag}/doc.md")


# ---------------------------------------------------------------------------
# Schemas y prompt
# ---------------------------------------------------------------------------


def test_schemas_segun_acceso():
    assert build_knowledge_tool_schemas(KnowledgeAccess()) == []
    read_only = build_knowledge_tool_schemas(_access(_legal("read")))
    names = [s["function"]["name"] for s in read_only]
    assert KNOWLEDGE_LISTAR in names and KNOWLEDGE_LEER in names
    assert KNOWLEDGE_ESCRIBIR not in names

    write = build_knowledge_tool_schemas(_access(_legal("write")), include_fetch_file=True)
    names = [s["function"]["name"] for s in write]
    assert KNOWLEDGE_ESCRIBIR in names
    assert "obtener_fichero_conocimiento" in names


def test_prompt_section_lista_areas_sin_contenido():
    section = knowledge_prompt_section(_access(_legal("read")))
    assert "legal" in section and "Legal" in section
    assert "listar_conocimiento" in section
    assert knowledge_prompt_section(KnowledgeAccess()) == ""


# ---------------------------------------------------------------------------
# Ejecución de tools
# ---------------------------------------------------------------------------


def test_listar_sin_ruta_devuelve_areas():
    result = json.loads(execute_knowledge_tool(KNOWLEDGE_LISTAR, {}, _access(_legal())))
    assert result["ok"] is True
    assert result["areas"][0]["area"] == "legal"


def test_leer_resuelve_nombre_corto_kn():
    storage = get_knowledge_storage()
    storage.save("legal/KN4_plantillas-nomenclaturas.md", b"# Plantilla tubo")
    storage.save("legal/KN10_politica-agentes.md", b"# Politica")
    access = _access(_legal("read"))

    ok = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "legal/KN4.md"}, access)
    )
    assert ok["ok"] is True
    assert ok["ruta"] == "legal/KN4_plantillas-nomenclaturas.md"
    assert ok["resuelto_desde"] == "legal/KN4.md"
    assert "Plantilla tubo" in ok["contenido"]

    miss = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "legal/KN1.md"}, access)
    )
    assert miss["ok"] is False
    assert "KN10_politica-agentes.md" not in miss.get("error", "")


def test_leer_documento_y_denegacion():
    storage = get_knowledge_storage()
    storage.save("legal/criterios.md", "# Criterios\nContenido útil".encode("utf-8"))
    access = _access(_legal("read"))

    ok = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "legal/criterios.md"}, access)
    )
    assert ok["ok"] is True
    assert "Contenido útil" in ok["contenido"]

    denied = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "comercial/otro.md"}, access)
    )
    assert denied["ok"] is False

    traversal = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "../fuera.md"}, access)
    )
    assert traversal["ok"] is False


def test_leer_binario_no_vuelca_contenido():
    get_knowledge_storage().save("legal/plantilla.docx", b"\x00\x01\x02binario")
    result = json.loads(
        execute_knowledge_tool(
            KNOWLEDGE_LEER, {"ruta": "legal/plantilla.docx"}, _access(_legal())
        )
    )
    assert result["ok"] is True
    assert result["contenido"] is None


def test_escribir_requiere_write_y_extension_texto():
    read_access = _access(_legal("read"))
    write_access = _access(_legal("write"))
    args = {"ruta": "legal/nuevo.md", "contenido": "# Nuevo", "motivo": "test"}

    denied = json.loads(execute_knowledge_tool(KNOWLEDGE_ESCRIBIR, args, read_access))
    assert denied["ok"] is False

    ok = json.loads(execute_knowledge_tool(KNOWLEDGE_ESCRIBIR, args, write_access))
    assert ok["ok"] is True
    assert get_knowledge_storage().load("legal/nuevo.md") == b"# Nuevo"

    binario = json.loads(
        execute_knowledge_tool(
            KNOWLEDGE_ESCRIBIR,
            {"ruta": "legal/malo.docx", "contenido": "x", "motivo": "test"},
            write_access,
        )
    )
    assert binario["ok"] is False


def test_escribir_exige_motivo():
    result = json.loads(
        execute_knowledge_tool(
            KNOWLEDGE_ESCRIBIR,
            {"ruta": "legal/x.md", "contenido": "y"},
            _access(_legal("write")),
        )
    )
    assert result["ok"] is False
    assert "motivo" in result["error"]


def test_lectura_trunca_documentos_largos(monkeypatch):
    # El knob tiene mínimo 500 (platform_runtime_settings): el techo real es ese.
    monkeypatch.setattr(settings, "KNOWLEDGE_READ_MAX_CHARS", 500)
    get_knowledge_storage().save("legal/largo.md", ("a" * 5000).encode("utf-8"))
    result = json.loads(
        execute_knowledge_tool(KNOWLEDGE_LEER, {"ruta": "legal/largo.md"}, _access(_legal()))
    )
    assert result["truncado"] is True
    assert len(result["contenido"]) <= 500


# ---------------------------------------------------------------------------
# Servicio de áreas (SQL) + prompt del agente
# ---------------------------------------------------------------------------


def test_area_service_crud_y_grants(db):
    from app.services import knowledge_area_service as svc

    tag = uuid4().hex[:8]
    area = svc.create_area(
        db, {"slug": f"ocupacion_{tag}", "name": "Ocupación", "description": "GDP"}
    )
    assert area.path_prefix == f"ocupacion_{tag}/"
    # README inicial creado: el grafo nace navegable.
    assert get_knowledge_storage().exists(f"ocupacion_{tag}/README.md")

    agent = Agent(slug=f"agente_area_{tag}", name="Agente Área", enabled=True)
    db.add(agent)
    db.flush()
    svc.sync_agent_knowledge_grants(
        db, agent, [{"area_slug": area.slug, "access_level": "write"}]
    )
    db.flush()
    db.expire(agent)
    grants = svc.agent_knowledge_grants_out(db, agent)
    mine = next(g for g in grants if g["area_slug"] == area.slug)
    assert mine["access_level"] == "write"

    # Revocar dejándolo fuera del sync.
    svc.sync_agent_knowledge_grants(db, agent, [])
    db.flush()
    db.expire(agent)
    grants = svc.agent_knowledge_grants_out(db, agent)
    mine = next(g for g in grants if g["area_slug"] == area.slug)
    assert mine["access_level"] == "none"


def test_system_prompt_incluye_indice_no_contenido(db):
    from app.services.llm.agent_system_prompt import build_agent_system_prompt

    tag = uuid4().hex[:8]
    area = KnowledgeArea(
        slug=f"legal_{tag}",
        name="Legal",
        path_prefix=f"legal_{tag}/",
        description="Criterios jurídicos de ocupación",
    )
    agent = Agent(slug=f"agente_p_{tag}", name="Agente Prompt", enabled=True, mission="Asistir")
    db.add_all([area, agent])
    db.flush()
    db.add(AgentKnowledgeGrant(agent_id=agent.id, area_id=area.id, access_level="read"))
    db.flush()
    get_knowledge_storage().save(
        f"legal_{tag}/secreto.md", "CONTENIDO-QUE-NO-VA-AL-PROMPT".encode("utf-8")
    )
    loaded = (
        db.query(Agent)
        .options(
            joinedload(Agent.knowledge_grants).joinedload(AgentKnowledgeGrant.area),
            joinedload(Agent.skills),
        )
        .filter(Agent.id == agent.id)
        .first()
    )
    prompt = build_agent_system_prompt(loaded, None, None)
    assert f"legal_{tag}" in prompt
    assert "listar_conocimiento" in prompt
    # El contenido de los documentos ya no viaja en el system prompt.
    assert "CONTENIDO-QUE-NO-VA-AL-PROMPT" not in prompt


# ---------------------------------------------------------------------------
# Migración knowledge_docs → área general + grant (idempotente)
# ---------------------------------------------------------------------------


def _agent_with_docs(db: Session, tag: str) -> Agent:
    doc = KnowledgeDoc(
        slug=f"criterio_{tag}",
        name="Criterio histórico",
        type="criterio",
        version="v1",
        status="publicado",
        excerpt="Texto migrado.",
    )
    agent = Agent(slug=f"agente_mig_{tag}", name="Agente migración", enabled=True)
    agent.knowledge_docs.append(doc)
    db.add_all([doc, agent])
    db.flush()
    return agent


def test_migrate_concede_grant_de_lectura(db):
    from scripts.migrate_knowledge_to_blob import migrate

    tag = uuid4().hex[:8]
    agent = _agent_with_docs(db, tag)
    other = Agent(slug=f"sin_docs_{tag}", name="Sin docs", enabled=True)
    db.add(other)
    db.flush()

    result = migrate(db)
    assert result["docs"] >= 1
    assert result["granted"] >= 1

    grants = (
        db.query(AgentKnowledgeGrant)
        .filter(AgentKnowledgeGrant.agent_id == agent.id)
        .all()
    )
    assert len(grants) == 1
    assert grants[0].access_level == "read"
    area = db.query(KnowledgeArea).filter(KnowledgeArea.id == grants[0].area_id).one()
    assert area.slug == "general"
    assert db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == other.id).count() == 0
    # La tabla histórica no se toca.
    db.refresh(agent)
    assert len(agent.knowledge_docs) == 1


def test_migrate_dos_veces_no_duplica_ni_borra(db):
    from scripts.migrate_knowledge_to_blob import migrate

    tag = uuid4().hex[:8]
    agent = _agent_with_docs(db, tag)

    first = migrate(db)
    second = migrate(db)
    assert first["granted"] >= 1
    assert second["granted"] == 0

    grants = (
        db.query(AgentKnowledgeGrant)
        .filter(AgentKnowledgeGrant.agent_id == agent.id)
        .all()
    )
    assert len(grants) == 1
    assert grants[0].access_level == "read"
    db.refresh(agent)
    assert len(agent.knowledge_docs) == 1


def test_obtener_fichero_persiste_source_path(db, monkeypatch):
    from app.models.agent_run import AgentRun
    from app.models.user import User
    from app.core.security import get_password_hash
    from app.services.knowledge_tools import KNOWLEDGE_OBTENER_FICHERO
    from app.services.run_file_service import get_run_file
    from app.services.run_file_storage import reset_run_file_storage

    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "memory")
    reset_run_file_storage()
    tag = uuid4().hex[:8]
    get_knowledge_storage().save("legal/plantillas/tres_pestanas.xlsx", b"PK\x03\x04plantilla")
    user = User(
        email=f"kn.files.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Kn",
        last_name="Files",
        is_active=True,
        is_verified=True,
    )
    agent = Agent(slug=f"kn_files_{tag}", name="Kn Files", enabled=True)
    db.add_all([user, agent])
    db.flush()
    run = AgentRun(
        agent_id=agent.id,
        correlation_id=f"corr-kn-{tag}",
        status="running",
        context={},
        created_by=user.id,
    )
    db.add(run)
    db.flush()
    result = json.loads(
        execute_knowledge_tool(
            KNOWLEDGE_OBTENER_FICHERO,
            {"ruta": "legal/plantillas/tres_pestanas.xlsx", "key": "plantilla_excel_trabajo"},
            _access(_legal("read")),
            db=db,
            run=run,
        )
    )
    assert result["ok"] is True
    assert result["origen"] == "legal/plantillas/tres_pestanas.xlsx"
    rf = get_run_file(db, run, result["fichero"]["file_id"])
    assert rf is not None
    assert rf.source_path == "legal/plantillas/tres_pestanas.xlsx"
    assert result["fichero"]["origen"] == "legal/plantillas/tres_pestanas.xlsx"
