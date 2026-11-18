"""Ficheros de ciclos (B1): almacén, hash, retención y flujo bidireccional con LLM falso."""
import base64
import hashlib
import json
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.agent_run import AgentRun, AgentRunApproval, RunFile
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_service import create_run, provide_inputs
from app.services.run_file_service import (
    file_ref,
    is_implausible_run_file,
    load_run_file_content,
    purge_expired_run_files,
    run_file_out,
    safe_filename,
    save_run_file,
)
from app.services.run_file_storage import (
    MemoryRunFileStorage,
    RunFileStorageError,
    get_run_file_storage,
    reset_run_file_storage,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def memory_storage(monkeypatch):
    """Los tests usan el almacén en memoria, independientemente del entorno."""
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "memory")
    reset_run_file_storage()
    yield
    reset_run_file_storage()


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


class _FakeFunction:
    def __init__(self, name: str, arguments: dict):
        self.name = name
        self.arguments = json.dumps(arguments, ensure_ascii=False)


class _FakeToolCall:
    def __init__(self, name: str, arguments: dict):
        self.id = f"call_{uuid4().hex[:8]}"
        self.function = _FakeFunction(name, arguments)


class _FakeMsg:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or None


class _FakeResponse:
    def __init__(self, msg):
        self.choices = [type("C", (), {"message": msg})()]


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.seen_messages = []
        self.tool_results: list[dict] = []

    def __call__(self, messages, **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        for m in messages:
            if m.get("role") == "tool":
                try:
                    self.tool_results.append(json.loads(m["content"]))
                except (ValueError, TypeError):
                    pass
        if not self.responses:
            return _FakeResponse(_FakeMsg(content="sin guion"))
        return _FakeResponse(self.responses.pop(0))


def _mk_user(db, tag: str) -> User:
    user = User(
        email=f"carlos.files.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Carlos",
        last_name="Files",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str) -> Agent:
    agent = Agent(
        slug=f"ciclo_files_{tag}",
        name="Agente Ficheros Test",
        enabled=True,
        mode="reactive",
        mission="Procesar ficheros del ciclo.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    return agent


def _mk_run(db, tag: str) -> tuple[AgentRun, User]:
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        correlation_id=f"corr-{tag}",
        status="running",
        context={},
        created_by=user.id,
    )
    db.add(run)
    db.flush()
    return run, user


# ---------------------------------------------------------------------------
# Servicio: guardar, hash, tope, nombres
# ---------------------------------------------------------------------------

def test_save_run_file_hashes_and_stores(db):
    tag = uuid4().hex[:8]
    run, user = _mk_run(db, tag)
    content = "col1;col2\n1;2\n".encode("utf-8")

    rf = save_run_file(
        db, run,
        filename="../rutas\\raras/perímetro final.csv",
        content=content,
        content_type="text/csv",
        kind="aportacion",
        origin="persona",
        uploaded_by=user.id,
        context_key="perimetro",
    )
    db.commit()

    assert rf.sha256 == hashlib.sha256(content).hexdigest()
    assert rf.size_bytes == len(content)
    assert rf.filename == "perímetro final.csv"  # sin componentes de ruta
    assert rf.storage_ref == f"runs/{run.id}/{rf.id}"
    assert load_run_file_content(rf) == content

    ref = file_ref(rf)
    assert ref["file_id"] == rf.id and ref["sha256"] == rf.sha256

    # El binario sobrevive a "otro proceso" (misma memoria aquí; en PRO, Blob):
    # los metadatos se releen desde BD y el hash sigue cuadrando.
    fresh = SessionLocal()
    try:
        reloaded = fresh.query(RunFile).filter(RunFile.id == rf.id).one()
        assert hashlib.sha256(load_run_file_content(reloaded)).hexdigest() == reloaded.sha256
    finally:
        fresh.close()


def test_save_run_file_validations(db, monkeypatch):
    tag = uuid4().hex[:8]
    run, _user = _mk_run(db, tag)

    with pytest.raises(ValueError, match="vacío"):
        save_run_file(db, run, filename="x.txt", content=b"", kind="aportacion", origin="persona")
    with pytest.raises(ValueError, match="Tipo"):
        save_run_file(db, run, filename="x.txt", content=b"x", kind="rareza", origin="persona")
    with pytest.raises(ValueError, match="Origen"):
        save_run_file(db, run, filename="x.txt", content=b"x", kind="producto", origin="robot")

    monkeypatch.setattr(settings, "RUN_FILES_MAX_BYTES", 10)
    with pytest.raises(ValueError, match="tamaño máximo"):
        save_run_file(db, run, filename="x.txt", content=b"01234567890", kind="producto", origin="agente")


def test_metadata_only_registration(db):
    """Paquete documental no custodiado: fila sin binario, la evidencia es el sha256."""
    tag = uuid4().hex[:8]
    run, _user = _mk_run(db, tag)
    rf = save_run_file(
        db, run, filename="paquete.zip", content=None, kind="evidencia", origin="agente",
    )
    assert rf.storage_ref is None and rf.size_bytes == 0
    with pytest.raises(RunFileStorageError, match="no custodia"):
        load_run_file_content(rf)


def test_safe_filename():
    assert safe_filename("..\\..\\windows\\system32\\a.txt") == "a.txt"
    assert safe_filename("informe\x00final.xlsx") == "informefinal.xlsx"
    assert safe_filename("   ") == "fichero"
    assert len(safe_filename("x" * 500)) == 200


def test_implausible_xlsx_is_marked_suspicious(db):
    """Un xlsx de 10 bytes (NO_BINARIO) no es un Excel: se marca para el panel."""
    tag = uuid4().hex[:8]
    run, _user = _mk_run(db, tag)
    assert is_implausible_run_file("excel_trabajo_vays.xlsx", 10)
    assert not is_implausible_run_file("excel_trabajo_vays.xlsx", 4096)
    assert not is_implausible_run_file("nota.md", 10)
    assert not is_implausible_run_file("paquete.zip", 0)

    rf = save_run_file(
        db, run,
        filename="excel_trabajo_vays.xlsx",
        content=b"NO_BINARIO",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        kind="producto",
        origin="agente",
    )
    out = run_file_out(rf)
    assert out["suspicious"] is True
    assert out["size_bytes"] == 10

    ok = save_run_file(
        db, run,
        filename="nota.md",
        content=b"# notas\n",
        content_type="text/markdown",
        kind="producto",
        origin="agente",
    )
    assert run_file_out(ok)["suspicious"] is False


# ---------------------------------------------------------------------------
# Retención: purga del binario, metadatos intactos
# ---------------------------------------------------------------------------

def test_purge_respects_retention_by_kind(db, monkeypatch):
    tag = uuid4().hex[:8]
    # Aportaciones caducan a los 5 días; productos aguantan 30.
    monkeypatch.setattr(settings, "RUN_FILES_RETENTION_DAYS_APORTACION", 5)
    monkeypatch.setattr(settings, "RUN_FILES_RETENTION_DAYS_PRODUCTO", 30)
    monkeypatch.setattr(settings, "RUN_FILES_RETENTION_DAYS_EVIDENCIA", 30)
    # BD persistente: restos de otras corridas no deben inflar el recuento.
    purge_expired_run_files(db)

    run, _user = _mk_run(db, tag)
    old = save_run_file(db, run, filename="viejo.csv", content=b"a;b\n", kind="aportacion", origin="persona")
    keep = save_run_file(db, run, filename="producto.csv", content=b"c;d\n", kind="producto", origin="agente")
    run.status = "completed"
    run.finished_at = datetime.utcnow() - timedelta(days=10)
    db.commit()

    assert purge_expired_run_files(db) == 1
    db.refresh(old)
    db.refresh(keep)
    assert old.purged_at is not None
    assert old.sha256  # metadatos y hash se conservan
    assert keep.purged_at is None
    with pytest.raises(RunFileStorageError):
        load_run_file_content(old)
    assert load_run_file_content(keep) == b"c;d\n"

    # Un run activo nunca purga, aunque el fichero sea viejo.
    run.status = "waiting_input"
    run.finished_at = None
    db.commit()
    assert purge_expired_run_files(db) == 0


# ---------------------------------------------------------------------------
# Motor: flujo bidireccional con LLM falso
# ---------------------------------------------------------------------------

def test_agent_reads_saves_and_attaches_files(db, monkeypatch):
    """Criterios B1: entrada por lanzamiento, lectura por referencia, artefacto
    del agente descargable y adjunto en la aprobación."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    csv_in = "activo;estado\nA-1;ok\nA-2;reservado\n"

    fake = FakeLLM([
        # Avance 1: lee el fichero aportado, genera el artefacto y pide aprobación adjuntándolo.
        _FakeMsg(tool_calls=[_FakeToolCall("leer_fichero_ciclo", {"file_id": "PENDIENTE"})]),
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {"nombre": "tubo.csv", "contenido_texto": "activo\nA-1\n", "key": "tubo", "kind": "producto"},
        )]),
    ])

    # El primer tool_call necesita el file_id real, que solo existe tras create_run:
    # se inyecta leyéndolo del contexto que llega en el system prompt.
    def llm_with_dynamic_ids(messages, **kwargs):
        system = messages[0]["content"]
        marker = '"file_id": "'
        if marker in system:
            fid = system.split(marker, 1)[1].split('"', 1)[0]
            for msg in fake.responses:
                for tc in msg.tool_calls or []:
                    tc.function.arguments = tc.function.arguments.replace("PENDIENTE", fid)
        return fake(messages, **kwargs)

    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", llm_with_dynamic_ids)

    run = create_run(
        db, agent, user,
        initial_files=[{
            "key": "excel_perimetro",
            "filename": "perimetro.csv",
            "content_type": "text/csv",
            "content": csv_in.encode("utf-8"),
        }],
    )

    # La referencia del adjunto de lanzamiento está en el contexto (nunca el binario).
    ref = run.context["excel_perimetro"]
    assert ref["sha256"] == hashlib.sha256(csv_in.encode("utf-8")).hexdigest()
    assert "activo;estado" not in json.dumps(run.context)

    # El agente leyó el contenido real por referencia.
    read_results = [r for r in fake.tool_results if r.get("contenido")]
    assert any("A-2;reservado" in (r.get("contenido") or "") for r in read_results)

    # El artefacto del agente quedó registrado y su referencia en el contexto.
    tubo = db.query(RunFile).filter(RunFile.run_id == run.id, RunFile.filename == "tubo.csv").one()
    assert tubo.origin == "agente" and tubo.kind == "producto"
    assert run.context["tubo"]["file_id"] == tubo.id
    assert load_run_file_content(tubo) == b"activo\nA-1\n"

    # Tras quedarse sin guion, el run escala (sin tool de control): estado esperado del fake.
    assert run.status in ("escalated", "waiting_approval")


def test_approval_attachments_validated_and_persisted(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {"nombre": "stock.csv", "contenido_texto": "s\n1\n", "key": "stock"},
        )]),
        # Primer intento con un adjunto inexistente: el motor devuelve error al modelo.
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_aprobacion",
            {"key": "vb", "titulo": "VB stock", "contexto": "Revisa el stock.", "adjuntos": ["no-existe"]},
        )]),
        # Reintento con el adjunto correcto (se inyecta el file_id real).
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_aprobacion",
            {"key": "vb", "titulo": "VB stock", "contexto": "Revisa el stock.", "adjuntos": ["STOCK_ID"]},
        )]),
    ])

    def llm(messages, **kwargs):
        # Sustituye STOCK_ID por el file_id real en cuanto el guardado devuelva la ref.
        for m in messages:
            if m.get("role") == "tool" and '"file_id"' in (m.get("content") or ""):
                fid = json.loads(m["content"])["fichero"]["file_id"]
                for msg in fake.responses:
                    for tc in msg.tool_calls or []:
                        tc.function.arguments = tc.function.arguments.replace("STOCK_ID", fid)
        return fake(messages, **kwargs)

    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", llm)

    run = create_run(db, agent, user)
    assert run.status == "waiting_approval"
    approval = db.query(AgentRunApproval).filter(AgentRunApproval.run_id == run.id).one()
    assert approval.attachments and approval.attachments[0]["nombre"] == "stock.csv"
    # El intento con adjunto inválido quedó registrado como control inválido.
    assert any("adjunto desconocido" in (s.title or "") for s in run.steps if s.kind == "error")


def test_file_request_roundtrip(db, monkeypatch):
    """solicitar_datos tipo fichero → subida → la referencia entra como valor."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "solicitar_datos",
            {"peticiones": [{"key": "excel_stock", "prompt": "Sube el excel de stock", "tipo": "fichero"}]},
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "hecho", "exito": True})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "waiting_input"
    assert run.waiting_on["requests"][0]["tipo"] == "fichero"

    # La persona sube el fichero (equivalente a POST /runs/{id}/files) y aporta la ref.
    rf = save_run_file(
        db, run, filename="stock.xlsx", content=b"\x50\x4b\x03\x04fake-xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        kind="aportacion", origin="persona", uploaded_by=user.id, context_key="excel_stock",
    )
    db.commit()
    run = provide_inputs(db, run, user, {"excel_stock": file_ref(rf)})
    assert run.status == "pending_close"
    assert run.context["excel_stock"]["file_id"] == rf.id


def test_guardar_fichero_base64(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    binary = bytes(range(256))
    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {"nombre": "binario.bin", "contenido_base64": base64.b64encode(binary).decode()},
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "ok"})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    rf = db.query(RunFile).filter(RunFile.run_id == run.id).one()
    assert load_run_file_content(rf) == binary
    assert rf.sha256 == hashlib.sha256(binary).hexdigest()


def test_storage_backend_selection(monkeypatch):
    monkeypatch.setattr(settings, "RUN_FILES_BACKEND", "auto")
    monkeypatch.setattr(settings, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "")
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", "")
    reset_run_file_storage()
    assert isinstance(get_run_file_storage(), MemoryRunFileStorage)

    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "https://staacwppro.blob.core.windows.net")
    reset_run_file_storage()
    from app.services.run_file_storage import AzureBlobRunFileStorage

    assert isinstance(get_run_file_storage(), AzureBlobRunFileStorage)
    reset_run_file_storage()


def test_storage_fails_closed_in_production(monkeypatch):
    """Fail-closed: en production sin Azure configurado el almacén no cae a memoria: revienta."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "")
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", "")

    for backend in ("auto", "memory"):
        monkeypatch.setattr(settings, "RUN_FILES_BACKEND", backend)
        reset_run_file_storage()
        with pytest.raises(RunFileStorageError, match="producción"):
            get_run_file_storage()
    reset_run_file_storage()


def test_production_startup_check_lists_missing_config(monkeypatch):
    """Lo obligatorio en production se comprueba al arrancar y rompe si falta."""
    from app.core.startup_checks import ensure_production_config, production_config_errors

    monkeypatch.setattr(settings, "LLM_PROVIDER", "azure")
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(settings, "AZURE_STORAGE_ACCOUNT_URL", "")
    monkeypatch.setattr(settings, "RUNS_TICK_TOKEN", "")
    monkeypatch.setattr(settings, "AZURE_OPENAI_ENDPOINT", "")

    errors = "\n".join(production_config_errors())
    assert "AZURE_STORAGE_CONNECTION_STRING" in errors
    assert "AZURE_OPENAI_ENDPOINT" in errors
    # Con el ticker en proceso activo (default) el tick externo es opcional.
    assert "RUNS_TICK_TOKEN" not in errors

    # Invariante de despertar: sin ticker, el token pasa a ser obligatorio.
    monkeypatch.setattr(settings, "RUNS_TICKER_ENABLED", False)
    assert "RUNS_TICK_TOKEN" in "\n".join(production_config_errors())
    monkeypatch.setattr(settings, "RUNS_TICK_TOKEN", "token-secreto")
    assert "RUNS_TICK_TOKEN" not in "\n".join(production_config_errors())
    monkeypatch.setattr(settings, "RUNS_TICKER_ENABLED", True)

    # Fuera de production no bloquea; en production sí.
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    ensure_production_config()
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(RuntimeError, match="AZURE_STORAGE_CONNECTION_STRING"):
        ensure_production_config()

    # Con todo configurado, production arranca.
    monkeypatch.setattr(
        settings, "AZURE_STORAGE_CONNECTION_STRING", "DefaultEndpointsProtocol=https;AccountName=x;AccountKey=y"
    )
    monkeypatch.setattr(settings, "AZURE_OPENAI_ENDPOINT", "https://foo.openai.azure.com")
    monkeypatch.setattr(settings, "MICROSOFT_OAUTH_ENABLED", False)
    assert production_config_errors() == []
    ensure_production_config()


def test_prompt_lista_ficheros_disponibles_con_nombre_y_tipo(db):
    """El prompt presenta los adjuntos ya presentes para que el agente no pida otro Excel."""
    tag = uuid4().hex[:8]
    run, user = _mk_run(db, tag)
    agent = db.query(Agent).filter(Agent.id == run.agent_id).one()
    save_run_file(
        db, run,
        filename="Bucket_20260714_Anexo1_AAII_Norte para VAyS.xlsx",
        content=b"PK\x03\x04fake-xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        kind="aportacion",
        origin="persona",
        uploaded_by=user.id,
        context_key="bucket_20260714_anexo1_aaii_norte_para_vays",
    )
    prompt = agent_run_engine.build_run_system_prompt(db, agent, run)
    assert "FICHEROS YA DISPONIBLES EN ESTE CICLO" in prompt
    assert "Bucket_20260714_Anexo1_AAII_Norte para VAyS.xlsx" in prompt
    assert "xlsx" in prompt
    assert "pedir de nuevo un fichero del mismo tipo" in prompt
    assert "bucket_20260714_anexo1_aaii_norte_para_vays" in prompt
    assert "nota, un resumen o un CSV corto" in prompt
    assert "excel_escribir" in prompt
    assert "Para entregar un artefacto que las personas deban descargar usa" not in prompt


def test_prompt_separa_persona_conocimiento_y_omite_productos(db):
    tag = uuid4().hex[:8]
    run, user = _mk_run(db, tag)
    agent = db.query(Agent).filter(Agent.id == run.agent_id).one()
    save_run_file(
        db, run,
        filename="insumo.xlsx",
        content=b"PK\x03\x04persona",
        kind="aportacion",
        origin="persona",
        uploaded_by=user.id,
        context_key="excel_perimetro",
    )
    save_run_file(
        db, run,
        filename="tres_pestanas.xlsx",
        content=b"PK\x03\x04plantilla",
        kind="aportacion",
        origin="agente",
        context_key="plantilla_excel_trabajo",
        source_path="area/plantillas/tres_pestanas.xlsx",
    )
    save_run_file(
        db, run,
        filename="producto_ciclo.xlsx",
        content=b"PK\x03\x04producto",
        kind="producto",
        origin="agente",
        context_key="excel_trabajo",
    )
    prompt = agent_run_engine.build_run_system_prompt(db, agent, run)
    assert "FICHEROS YA DISPONIBLES EN ESTE CICLO" in prompt
    assert "insumo.xlsx" in prompt
    assert "PLANTILLAS Y FICHEROS DE CONOCIMIENTO CARGADOS EN ESTE CICLO" in prompt
    assert "area/plantillas/tres_pestanas.xlsx" in prompt
    assert "no son intercambiables entre fases" in prompt
    available, _, knowledge = prompt.partition("PLANTILLAS Y FICHEROS DE CONOCIMIENTO")
    assert "tres_pestanas.xlsx" not in available or "area/plantillas/tres_pestanas.xlsx" in knowledge
    assert "producto_ciclo.xlsx" not in available
    assert "producto_ciclo.xlsx" not in knowledge


def test_save_run_file_persiste_source_path(db):
    tag = uuid4().hex[:8]
    run, _user = _mk_run(db, tag)
    rf = save_run_file(
        db, run,
        filename="plantilla.xlsx",
        content=b"PK\x03\x04x",
        kind="aportacion",
        origin="agente",
        context_key="plantilla",
        source_path="area/plantillas/plantilla.xlsx",
    )
    assert rf.source_path == "area/plantillas/plantilla.xlsx"
    assert file_ref(rf)["origen"] == "area/plantillas/plantilla.xlsx"
    assert run_file_out(rf)["source_path"] == "area/plantillas/plantilla.xlsx"


def test_guardar_fichero_rechaza_binario_y_acepta_texto(db, monkeypatch):
    """Criterio: .xlsx y .pdf por esta vía fallan en voz alta; .md y .csv siguen."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    db.commit()

    fake = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {
                "nombre": "excel_trabajo_vays.xlsx",
                "contenido_texto": "NO_BINARIO",
                "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "kind": "producto",
                "key": "excel_trabajo",
            },
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {
                "nombre": "informe.pdf",
                "contenido_base64": base64.b64encode(b"esto no es un pdf").decode(),
            },
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {"nombre": "nota.md", "contenido_texto": "# perímetro\nlisto\n", "kind": "producto"},
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall(
            "guardar_fichero_ciclo",
            {"nombre": "corto.csv", "contenido_texto": "id;estado\n1;ok\n", "kind": "producto"},
        )]),
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "ok"})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", fake)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"

    errors = [r for r in fake.tool_results if r.get("ok") is False]
    assert any("excel_escribir" in (r.get("error") or "") for r in errors)
    assert any("bytes mágicos" in (r.get("error") or "") for r in errors)

    names = {rf.filename for rf in db.query(RunFile).filter(RunFile.run_id == run.id)}
    assert "excel_trabajo_vays.xlsx" not in names
    assert "informe.pdf" not in names
    assert "nota.md" in names
    assert "corto.csv" in names
    assert "excel_trabajo" not in (run.context or {})

    failed_steps = [s for s in run.steps if s.kind == "tool_call" and (s.detail or {}).get("ok") is False]
    assert any("guardar_fichero_ciclo" in (s.title or "") for s in failed_steps)
    assert any("excel_escribir" in str((s.detail or {}).get("error") or "") for s in failed_steps)


def test_file_guardar_guardrail_unit():
    """Los dos caminos: texto válido pasa; binario rechazado nombra la tool correcta."""
    ok_md = agent_run_engine._file_guardar_guardrail("nota.md", b"# hola\n", from_base64=False)
    ok_csv = agent_run_engine._file_guardar_guardrail("corto.csv", b"a;b\n1;2\n", from_base64=False)
    assert ok_md is None and ok_csv is None

    xlsx = agent_run_engine._file_guardar_guardrail(
        "excel_trabajo_vays.xlsx", b"NO_BINARIO", from_base64=False,
    )
    assert xlsx is not None and "excel_escribir" in xlsx
    xlsx_vacio = agent_run_engine._file_guardar_ext("excel_trabajo_vays.xlsx")
    assert xlsx_vacio in agent_run_engine._FILE_GUARDAR_EXCEL_EXTS

    pdf = agent_run_engine._file_guardar_guardrail(
        "informe.pdf", b"esto no es un pdf", from_base64=True,
    )
    assert pdf is not None and "bytes mágicos" in pdf
