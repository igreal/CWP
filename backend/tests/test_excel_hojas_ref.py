"""excel_escribir por referencias: el modelo nombra el paso; Kiril inyecta las filas."""
import json
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.agent_run import AgentRun
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.user import User
from app.services import agent_run_engine
from app.services.agent_run_engine import add_step
from app.services.agent_run_service import create_run
from app.services.mcp_artifacts import (
    HOJAS_PAYLOAD_KEY,
    extract_filas,
    hydrate_tool_args,
    load_tool_result,
    project_filas,
    sanitize_trace_args,
    store_tool_result,
)
from app.services.run_file_storage import reset_run_file_storage
from app.services.tool_result_llm import CYCLE_TOOL_RESULT_MAX_CHARS
from app.services.tool_result_trace import summarize_tool_result

PERIMETRO_IDS = ["6674", "5319", "6003", "8257", "8982"]


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def memory_storage(monkeypatch):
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


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.seen_messages = []

    def __call__(self, messages, **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        if not self.responses:
            return type("R", (), {"choices": [type("C", (), {"message": _FakeMsg(content="sin guion")})()]})()
        msg = self.responses.pop(0)
        return type("R", (), {"choices": [type("C", (), {"message": msg})()]})()


def _mk_user(db, tag: str) -> User:
    user = User(
        email=f"href.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Href",
        last_name="Runs",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _mk_agent(db, tag: str) -> Agent:
    agent = Agent(
        slug=f"href_{tag}",
        name="Agente Hojas Ref",
        enabled=True,
        mode="reactive",
        mission="Generar el Excel de trabajo por referencias.",
        routing_users=[],
        checkpoint_config={"type": "autonomous", "approvers": ["isabel"]},
    )
    db.add(agent)
    db.flush()
    return agent


def _run(db) -> AgentRun:
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    run = AgentRun(
        agent_id=agent.id,
        created_by=user.id,
        correlation_id=f"corr-href-{tag}",
        status="running",
        context={},
    )
    db.add(run)
    db.flush()
    return run


def _store_ok_filas(db, run: AgentRun, seq: int, filas: list, *, tool: str = "query_bucket_vays") -> None:
    step = add_step(
        db, run, "tool_call", tool,
        detail={"ok": True, "tool": tool, "total": len(filas)},
    )
    if step.seq != seq:
        step.seq = seq
        db.flush()
    content = json.dumps({
        "ok": True,
        "server": "sareb",
        "tool": tool,
        "data": {"ok": True, "filas": filas, "total": len(filas)},
    }, ensure_ascii=False)
    store_tool_result(run, seq, content)


def _perimetro_filas(ids: list[str]) -> list[dict]:
    return [
        {"ID_ACTIVO_SAREB": i, "DES_SERVICER_COMERCIAL": "Anticipa", "ESTRATEGIA": "VAyS"}
        for i in ids
    ]


def _bucket_filas(ids: list[str]) -> list[dict]:
    return [
        {
            "ID_SAREB": i,
            "COD_INMUEBLE_COMPLETO": f"CH-{i}",
            "DES_BUCKET_BALANCE": "Activo",
            "RESERVADO": "NO",
            "EXTRA_COL": "x",
        }
        for i in ids
    ]


def _ps_filas(ids: list[str], n_cols: int = 12) -> list[dict]:
    extra = {f"COL_{j}": f"v{j}" for j in range(n_cols)}
    return [{"CODIGO_INMUEBLE_COMPLETO": f"CH-{i}", "ID_SAREB": i, **extra} for i in ids]


def test_hydrate_hojas_ref_five_real_assets(db):
    run = _run(db)
    _store_ok_filas(db, run, 7, _perimetro_filas(PERIMETRO_IDS), tool="excel_rango")
    _store_ok_filas(db, run, 8, _bucket_filas(PERIMETRO_IDS), tool="query_bucket_vays")
    _store_ok_filas(db, run, 9, _ps_filas(PERIMETRO_IDS), tool="datos_basicos_inmueble")
    db.flush()

    args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_trabajo.xlsx",
        "hojas_ref": [
            {"hoja": "Perimetro", "desde": "paso:7"},
            {
                "hoja": "Bucket",
                "desde": "paso:8",
                "columnas": ["ID_SAREB", "COD_INMUEBLE_COMPLETO", "DES_BUCKET_BALANCE"],
            },
            {"hoja": "PS", "desde": "paso:9"},
        ],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert [h["nombre"] for h in payload] == ["Perimetro", "Bucket", "PS"]
    peri_ids = [row[0] for row in payload[0]["filas"][1:]]
    assert peri_ids == PERIMETRO_IDS
    assert "261939" not in json.dumps(payload)
    assert payload[1]["filas"][0] == ["ID_SAREB", "COD_INMUEBLE_COMPLETO", "DES_BUCKET_BALANCE"]
    assert "EXTRA_COL" not in payload[1]["filas"][0]
    assert "hojas_json" not in args


def test_hydrate_hojas_ref_63_wide_ps(db):
    run = _run(db)
    ids = [str(6000 + i) for i in range(63)]
    _store_ok_filas(db, run, 7, _perimetro_filas(ids))
    _store_ok_filas(db, run, 8, _bucket_filas(ids))
    _store_ok_filas(db, run, 9, _ps_filas(ids, n_cols=80), tool="datos_basicos_inmueble")
    db.flush()

    args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_63.xlsx",
        "hojas_ref": json.dumps([
            {"hoja": "Perimetro", "desde": "paso:7"},
            {"hoja": "Bucket", "desde": "paso:8"},
            {"hoja": "PS", "desde": "paso:9"},
        ]),
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert len(payload[0]["filas"]) == 64
    assert len(payload[2]["filas"][0]) == 82
    assert [row[0] for row in payload[0]["filas"][1:]] == ids


def test_hydrate_hojas_ref_filtro_diez_a_cinco(db):
    run = _run(db)
    filas = []
    for codigo in ["PK-001", "PK-002", "PK-003", "PK-004", "PK-005"]:
        filas.append({"CODIGO_INMUEBLE_COMPLETO": codigo, "SOCIEDAD": "SAREB S.A."})
        filas.append({"CODIGO_INMUEBLE_COMPLETO": codigo, "SOCIEDAD": "SOCIEDAD NO INVENTARIABLE"})
    _store_ok_filas(db, run, 10, filas, tool="datos_basicos_inmueble")
    db.flush()

    args, err = hydrate_tool_args(db, run, {
        "nombre": "trabajo.xlsx",
        "hojas_ref": [
            {"hoja": "PS", "desde": "paso:10", "filtro": {"SOCIEDAD": "SAREB S.A."}},
        ],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert len(payload[0]["filas"]) == 6
    assert [row[1] for row in payload[0]["filas"][1:]] == ["SAREB S.A."] * 5
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["filtro"] == {"SOCIEDAD": "SAREB S.A."}
    assert refs[0]["filas_entrada"] == 10
    assert refs[0]["filas_salida"] == 5
    assert "PK-001" not in json.dumps(refs)


def test_hydrate_hojas_ref_filtro_boolean_vs_falso_no_culpa_columna(db):
    run = _run(db)
    filas = [
        {"ID_SAREB": 351568, "CD_PROMOCION_PRNX": 9436, "RESERVADO": "Falso"},
        {"ID_SAREB": 160808, "CD_PROMOCION_PRNX": 4799, "RESERVADO": "Falso"},
    ]
    _store_ok_filas(db, run, 12, filas, tool="query_bucket_vays")
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "tubo_vays.xlsx",
        "hojas_ref": [{
            "hoja": "Tubo",
            "desde": "paso:12",
            "filtro": {"RESERVADO": False},
            "derivadas": [
                {"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"},
                {"nombre": "CODIGO", "constante": "999999"},
            ],
            "columnas": ["PROYECTO", "CODIGO"],
        }],
    })
    assert err is not None
    assert "el paso 12" in err
    assert "no dejó filas" in err
    assert "Falso" in err
    assert "columna «de» no presente" not in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_filtro_columna_inexistente(db):
    run = _run(db)
    _store_ok_filas(db, run, 10, [{"CODIGO": "A", "GRUPO": "X"}], tool="datos_basicos_inmueble")
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "PS", "desde": "paso:10", "filtro": {"NO_EXISTE": "x"}}],
    })
    assert err and "NO_EXISTE" in err
    assert "columnas disponibles:" in err
    assert "CODIGO" in err
    assert "GRUPO" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_columnas_inexistente_lista_disponibles(db):
    run = _run(db)
    _store_ok_filas(db, run, 8, [{"COL_ID": "A-1", "NOTA": "x"}])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "Datos", "desde": "paso:8", "columnas": ["NO_EXISTE"]}],
    })
    assert err and "NO_EXISTE" in err
    assert "columnas disponibles:" in err
    assert "COL_ID" in err
    assert "NOTA" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_columnas_inexistente_toca_y_resto(db):
    run = _run(db)
    wide = {f"COL_{i:02d}": i for i in range(30)}
    _store_ok_filas(db, run, 6, [wide])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "Ancha", "desde": "paso:6", "columnas": ["FALTA"]}],
    })
    assert err and "FALTA" in err
    assert "columnas disponibles:" in err
    assert "(+10)" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_filtro_or_and(db):
    run = _run(db)
    filas = [
        {"ID": "1", "TIPO": "A", "ESTADO": "ok"},
        {"ID": "2", "TIPO": "B", "ESTADO": "ok"},
        {"ID": "3", "TIPO": "A", "ESTADO": "ko"},
    ]
    _store_ok_filas(db, run, 4, filas)
    db.flush()
    args_or, err_or = hydrate_tool_args(db, run, {
        "nombre": "or.xlsx",
        "hojas_ref": [{"hoja": "T", "desde": "paso:4", "filtro": {"TIPO": ["A", "B"]}}],
    })
    assert err_or is None
    assert json.loads(args_or["hojas_ref"])[0]["filas_salida"] == 3
    args_and, err_and = hydrate_tool_args(db, run, {
        "nombre": "and.xlsx",
        "hojas_ref": [{"hoja": "T", "desde": "paso:4", "filtro": {"TIPO": "A", "ESTADO": "ok"}}],
    })
    assert err_and is None
    payload = json.loads(args_and[HOJAS_PAYLOAD_KEY])
    assert payload[0]["filas"][1][0] == "1"
    assert json.loads(args_and["hojas_ref"])[0]["filas_salida"] == 1


def test_hydrate_failed_step_is_explicit_error(db):
    run = _run(db)
    add_step(db, run, "tool_call", "tool fallida: query_bucket_vays", detail={
        "ok": False, "tool": "query_bucket_vays", "error": "timeout SAP",
    })
    step = run.steps[-1]
    store_tool_result(run, step.seq, json.dumps({
        "ok": True,
        "data": {"ok": False, "error": "timeout SAP", "filas": []},
    }))
    db.flush()

    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "Bucket", "desde": f"paso:{step.seq}"}],
    })
    assert err and f"paso {step.seq} falló" in err
    assert "timeout SAP" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_missing_step_is_explicit_error(db):
    run = _run(db)
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "Perimetro", "desde": "paso:99"}],
    })
    assert err == "no existe el paso 99 en este ciclo"


def test_sanitize_trace_args_drops_rows():
    out = sanitize_trace_args({
        "nombre": "t.xlsx",
        "hojas_ref": [{"hoja": "P", "desde": "paso:7"}],
        "hojas_json": '[{"nombre":"P","filas":[["6674"]]}]',
        "hojas_payload": "[[...]]",
        "key": "excel_trabajo",
    })
    assert out["hojas_ref"][0]["desde"] == "paso:7"
    assert "hojas_json" not in out
    assert "hojas_payload" not in out
    assert "6674" not in json.dumps(out)


def test_summarize_keeps_referencias_not_filas():
    content = json.dumps({
        "ok": True,
        "data": {
            "ok": True,
            "referencias": [{
                "hoja": "PS",
                "desde": "paso:10",
                "filtro": {"SOCIEDAD": "SAREB S.A."},
                "derivadas": [{"nombre": "ALIAS", "de": "CODIGO"}],
                "filas_entrada": 10,
                "filas_salida": 5,
                "derivadas_n": 1,
            }],
            "filas": [{"CODIGO_INMUEBLE_COMPLETO": "PK-000-042-044-046", "SOCIEDAD": "SAREB S.A."}],
            "aviso": "devuelto 10 celdas de un libro que superaba el tope de 4",
            "truncado": True,
        },
    })
    out = summarize_tool_result(content)
    assert out["referencias"] == [{
        "hoja": "PS",
        "desde": "paso:10",
        "filtro": {"SOCIEDAD": "SAREB S.A."},
        "derivadas": [{"nombre": "ALIAS", "de": "CODIGO"}],
        "filas_entrada": 10,
        "filas_salida": 5,
        "derivadas_n": 1,
    }]
    assert out["truncado"] is True
    assert "tope" in out["aviso"]
    dumped = json.dumps(out)
    assert '"filas"' not in dumped
    assert "PK-000-042-044-046" not in dumped


def test_project_filas_and_extract():
    filas = extract_filas({"data": {"filas": _bucket_filas(["6674"])}})
    rows = project_filas(filas, ["ID_SAREB", "COD_INMUEBLE_COMPLETO"])
    assert rows == [["ID_SAREB", "COD_INMUEBLE_COMPLETO"], ["6674", "CH-6674"]]


def test_cycle_excel_escribir_refs_not_invented_rows(db, monkeypatch):
    """Un ciclo: tres tools con filas reales → excel_escribir por paso:N. Traza sin filas."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_href_{tag}", name="Utils", status="activo")
    db.add(server)
    db.flush()
    tools = []
    for name in ("query_perimetro", "query_bucket_vays", "datos_basicos_inmueble", "excel_escribir"):
        tool = McpTool(
            server_id=server.id, slug=f"{name}_{tag}", name=name,
            description=name, governance="write" if name == "excel_escribir" else "read",
        )
        db.add(tool)
        tools.append(tool)
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    for tool in tools:
        db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool.id))
    db.commit()

    captured_hydrate: list[dict] = []

    def fake_exec(name, args, registry, **kwargs):
        if name == "excel_escribir":
            hydrated, err = hydrate_tool_args(kwargs["db"], kwargs["run"], args)
            if err:
                return json.dumps({"ok": False, "error": err}, ensure_ascii=False), name, False
            captured_hydrate.append(hydrated)
            refs = hydrated.get("hojas_ref")
            return json.dumps({
                "ok": True,
                "server": server.slug,
                "tool": name,
                "data": {
                    "ok": True,
                    "nombre": "excel_trabajo.xlsx",
                    "referencias": json.loads(refs) if isinstance(refs, str) else refs,
                    "fichero": {"file_id": "f-xlsx", "nombre": "excel_trabajo.xlsx"},
                },
            }, ensure_ascii=False), name, False
        filas = {
            "query_perimetro": _perimetro_filas(PERIMETRO_IDS),
            "query_bucket_vays": _bucket_filas(PERIMETRO_IDS),
            "datos_basicos_inmueble": _ps_filas(PERIMETRO_IDS),
        }[name]
        return json.dumps({
            "ok": True,
            "server": "sareb",
            "tool": name,
            "data": {"ok": True, "filas": filas, "total": len(filas)},
        }, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[
                _FakeToolCall("query_perimetro", {}),
                _FakeToolCall("query_bucket_vays", {"ids_sareb": "6674,5319,6003,8257,8982"}),
                _FakeToolCall("datos_basicos_inmueble", {"codigos_inmueble": "CH-6674"}),
            ]),
            _FakeMsg(tool_calls=[
                _FakeToolCall("excel_escribir", {
                    "nombre": "excel_trabajo.xlsx",
                    "hojas_ref": [
                        {"hoja": "Perimetro", "desde": "paso:3"},
                        {"hoja": "Bucket", "desde": "paso:4"},
                        {"hoja": "PS", "desde": "paso:5"},
                    ],
                    "key": "excel_trabajo",
                }),
                _FakeToolCall("finalizar_ciclo", {"resumen": "excel listo", "exito": True}),
            ]),
        ]),
    )

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    assert captured_hydrate
    payload = json.loads(captured_hydrate[0][HOJAS_PAYLOAD_KEY])
    assert [row[0] for row in payload[0]["filas"][1:]] == PERIMETRO_IDS
    assert "261939" not in json.dumps(payload)

    write_steps = [s for s in run.steps if (s.detail or {}).get("tool") == "excel_escribir"]
    assert len(write_steps) == 1
    dumped = json.dumps(write_steps[0].detail)
    assert "6674" not in dumped
    assert "filas" not in dumped
    assert "hojas_payload" not in dumped
    assert "hojas_json" not in dumped
    assert write_steps[0].detail["referencias"][0]["desde"] == "paso:3"
    args = write_steps[0].detail.get("args") or {}
    assert "hojas_ref" in args
    assert "hojas_json" not in args


def test_cycle_compact_wide_table_store_keeps_filas(db, monkeypatch):
    """El modelo ve un compacto; pasos/N.json conserva las filas para hojas_ref."""
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"datos_wide_{tag}", name="Datos", status="activo")
    db.add(server)
    db.flush()
    tool = McpTool(
        server_id=server.id, slug=f"query_tabla_{tag}", name="query_tabla",
        description="tabla", governance="read",
    )
    db.add(tool)
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="all"))
    db.commit()

    ids = [str(6000 + i) for i in range(62)]
    filas = _ps_filas(ids, n_cols=300)
    payload = json.dumps({
        "ok": True,
        "server": server.slug,
        "tool": "query_tabla",
        "data": {"ok": True, "filas": filas, "total": len(filas), "ids_pedidos": ids},
    }, ensure_ascii=False)
    assert len(payload) > CYCLE_TOOL_RESULT_MAX_CHARS

    def fake_exec(name, args, registry, **kwargs):
        return payload, name, False

    llm = FakeLLM([
        _FakeMsg(tool_calls=[_FakeToolCall("query_tabla", {})]),
        _FakeMsg(tool_calls=[_FakeToolCall("finalizar_ciclo", {"resumen": "ok", "exito": True})]),
    ])
    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(agent_run_engine, "_chat_completion_with_retry", llm)

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    assert len(llm.seen_messages) >= 2
    tool_msgs = [m for m in llm.seen_messages[1] if m.get("role") == "tool"]
    assert tool_msgs
    content = tool_msgs[0]["content"]
    assert len(content) <= CYCLE_TOOL_RESULT_MAX_CHARS
    data = json.loads(content).get("data") or {}
    assert "filas" not in data
    assert data["filas_en_paso"] == 62
    assert "hojas_ref" in data["aviso"]

    steps = [s for s in run.steps if (s.detail or {}).get("tool") == "query_tabla"]
    assert steps
    stored = load_tool_result(run, steps[0].seq)
    assert stored is not None
    assert len(extract_filas(stored)) == 62
    marker = filas[50]["COL_250"]
    assert marker in json.dumps(stored, ensure_ascii=False)
    assert marker not in content


# Nombres y literales de ejemplo (tubo de julio). La pieza no los conoce.
_TUBO_COLS = ["PROYECTO", "TIPO", "CLAVE1", "CLAVE2", "CLAVE3", "CLAVE4", "CODIGO", "VALOR"]
_TUBO_DERIVADAS = [
    {"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"},
    {"nombre": "TIPO", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 1},
    {"nombre": "CLAVE1", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 2},
    {"nombre": "CLAVE2", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 3},
    {"nombre": "CLAVE3", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 4},
    {"nombre": "CLAVE4", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 5},
    {"nombre": "CODIGO", "constante": "999999"},
    {"nombre": "VALOR", "constante": "VAYS20260801"},
]


def _julio_codigos() -> list[str]:
    out = ["VI-000-042-928-588"]
    n = 1
    for tipo, count in (("VI", 53), ("PK", 6), ("CH", 2), ("SU", 1)):
        for _ in range(count):
            out.append(f"{tipo}-000-042-{n:03d}-{100 + n:03d}")
            n += 1
    assert len(out) == 63
    return out


def _julio_bucket_filas() -> list[dict]:
    return [
        {
            "COD_INMUEBLE_COMPLETO": codigo,
            "CD_PROMOCION_PRNX": "CD_PROMOCION_PRNX",
            "EXTRA": "x",
        }
        for codigo in _julio_codigos()
    ]


def test_hydrate_hojas_ref_derivadas_three_forms(db):
    run = _run(db)
    filas = [
        {"ORIGEN": "AB-01-99", "COPIA_DE": "ALFA", "RUIDO": "z"},
        {"ORIGEN": "CD-02-88", "COPIA_DE": "BETA", "RUIDO": "z"},
    ]
    _store_ok_filas(db, run, 4, filas)
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "t.xlsx",
        "hojas_ref": [{
            "hoja": "T",
            "desde": "paso:4",
            "derivadas": [
                {"nombre": "ALIAS", "de": "COPIA_DE"},
                {"nombre": "P1", "de": "ORIGEN", "separar": "-", "parte": 1},
                {"nombre": "P2", "de": "ORIGEN", "separar": "-", "parte": 2},
                {"nombre": "P3", "de": "ORIGEN", "separar": "-", "parte": 3},
                {"nombre": "FIJO", "constante": "K"},
            ],
            "columnas": ["ALIAS", "P1", "P2", "P3", "FIJO"],
        }],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert payload[0]["filas"] == [
        ["ALIAS", "P1", "P2", "P3", "FIJO"],
        ["ALFA", "AB", "01", "99", "K"],
        ["BETA", "CD", "02", "88", "K"],
    ]
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["derivadas_n"] == 5
    assert refs[0]["derivadas"][0] == {"nombre": "ALIAS", "de": "COPIA_DE"}
    dumped = json.dumps(refs)
    assert "AB-01-99" not in dumped
    assert "ALFA" not in dumped


def test_hydrate_hojas_ref_derivadas_de_inexistente(db):
    run = _run(db)
    _store_ok_filas(db, run, 4, [{"COL_A": "1", "COL_B": "2"}])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "T", "desde": "paso:4",
            "derivadas": [{"nombre": "X", "de": "NO_EXISTE"}],
        }],
    })
    assert err and "NO_EXISTE" in err
    assert "columnas disponibles:" in err
    assert "COL_A" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_derivadas_parte_fuera_de_rango(db):
    run = _run(db)
    _store_ok_filas(db, run, 4, [{"COD": "AA-BB"}])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "T", "desde": "paso:4",
            "derivadas": [{"nombre": "P3", "de": "COD", "separar": "-", "parte": 3}],
        }],
    })
    assert err and "AA-BB" in err
    assert "parte 3" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_sin_derivadas_igual_que_hoy(db):
    run = _run(db)
    _store_ok_filas(db, run, 8, _bucket_filas(["6674"]))
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{"hoja": "Bucket", "desde": "paso:8"}],
    })
    assert err is None
    refs = json.loads(args["hojas_ref"])
    assert "derivadas" not in refs[0]
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert payload[0]["filas"][0] == [
        "ID_SAREB", "COD_INMUEBLE_COMPLETO", "DES_BUCKET_BALANCE", "RESERVADO", "EXTRA_COL",
    ]


def test_hydrate_hojas_ref_derivadas_reproduce_tubo_julio(db):
    """Criterio 6: bucket → tubo, 63 filas × 8 columnas celda a celda."""
    run = _run(db)
    bucket = _julio_bucket_filas()
    _store_ok_filas(db, run, 17, bucket)
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "tubo.xlsx",
        "hojas_ref": [{
            "hoja": "Tubo",
            "desde": "paso:17",
            "derivadas": _TUBO_DERIVADAS,
            "columnas": _TUBO_COLS,
        }],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    rows = payload[0]["filas"]
    assert rows[0] == _TUBO_COLS
    assert len(rows) == 64
    assert rows[1] == [
        "CD_PROMOCION_PRNX", "VI", "000", "042", "928", "588", "999999", "VAYS20260801",
    ]
    tipos = [row[1] for row in rows[1:]]
    assert tipos.count("VI") == 54
    assert tipos.count("PK") == 6
    assert tipos.count("CH") == 2
    assert tipos.count("SU") == 1
    assert all(row[6] == "999999" for row in rows[1:])
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["derivadas_n"] == 8
    assert "VI-000-042-928-588" not in json.dumps(refs)


def test_cycle_excel_escribir_derivadas_args_via_referencia(db, monkeypatch):
    tag = uuid4().hex[:8]
    user = _mk_user(db, tag)
    agent = _mk_agent(db, tag)
    server = McpServer(slug=f"utils_der_{tag}", name="Utils", status="activo")
    db.add(server)
    db.flush()
    tools = []
    for name in ("query_bucket_vays", "excel_escribir"):
        tool = McpTool(
            server_id=server.id, slug=f"{name}_{tag}", name=name,
            description=name, governance="write" if name == "excel_escribir" else "read",
        )
        db.add(tool)
        tools.append(tool)
    db.flush()
    db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level="custom"))
    for tool in tools:
        db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool.id))
    db.commit()

    captured: list[dict] = []

    def fake_exec(name, args, registry, **kwargs):
        if name == "excel_escribir":
            hydrated, err = hydrate_tool_args(kwargs["db"], kwargs["run"], args)
            if err:
                return json.dumps({"ok": False, "error": err}, ensure_ascii=False), name, False
            captured.append(hydrated)
            refs = hydrated.get("hojas_ref")
            return json.dumps({
                "ok": True,
                "server": server.slug,
                "tool": name,
                "data": {
                    "ok": True,
                    "nombre": "tubo.xlsx",
                    "referencias": json.loads(refs) if isinstance(refs, str) else refs,
                    "fichero": {"file_id": "f-tubo", "nombre": "tubo.xlsx"},
                },
            }, ensure_ascii=False), name, False
        return json.dumps({
            "ok": True,
            "server": "sareb",
            "tool": name,
            "data": {"ok": True, "filas": _julio_bucket_filas(), "total": 63},
        }, ensure_ascii=False), name, False

    monkeypatch.setattr(agent_run_engine, "_execute_tool", fake_exec)
    monkeypatch.setattr(
        agent_run_engine,
        "_chat_completion_with_retry",
        FakeLLM([
            _FakeMsg(tool_calls=[_FakeToolCall("query_bucket_vays", {"ids_sareb": "6674"})]),
            _FakeMsg(tool_calls=[
                _FakeToolCall("excel_escribir", {
                    "nombre": "tubo.xlsx",
                    "hojas_ref": [{
                        "hoja": "Tubo",
                        "desde": "paso:3",
                        "derivadas": _TUBO_DERIVADAS,
                        "columnas": _TUBO_COLS,
                    }],
                    "key": "tubo",
                }),
                _FakeToolCall("finalizar_ciclo", {"resumen": "tubo listo", "exito": True}),
            ]),
        ]),
    )

    run = create_run(db, agent, user)
    assert run.status == "pending_close"
    payload = json.loads(captured[0][HOJAS_PAYLOAD_KEY])
    assert payload[0]["filas"][0] == _TUBO_COLS
    assert len(payload[0]["filas"]) == 64
    write_steps = [s for s in run.steps if (s.detail or {}).get("tool") == "excel_escribir"]
    dumped = json.dumps(write_steps[0].detail)
    assert "VI-000-042-928-588" not in dumped
    assert "filas" not in dumped
    assert write_steps[0].detail["args_via"]["hojas_ref"] == "referencia"
    assert write_steps[0].detail["referencias"][0]["derivadas_n"] == 8


def test_hydrate_hojas_ref_cruzar_between_steps(db):
    run = _run(db)
    _store_ok_filas(db, run, 12, _perimetro_filas(PERIMETRO_IDS), tool="excel_rango")
    _store_ok_filas(db, run, 13, _bucket_filas(PERIMETRO_IDS), tool="query_bucket_vays")
    db.flush()

    args, err = hydrate_tool_args(db, run, {
        "nombre": "trabajo.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:13",
            "cruzar": {
                "desde": "paso:12",
                "clave_izq": "ID_SAREB",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["DES_SERVICER_COMERCIAL", "ESTRATEGIA"],
            },
            "columnas": [
                "ID_SAREB", "COD_INMUEBLE_COMPLETO",
                "DES_SERVICER_COMERCIAL", "ESTRATEGIA",
            ],
        }],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    header = payload[0]["filas"][0]
    assert header == [
        "ID_SAREB", "COD_INMUEBLE_COMPLETO",
        "DES_SERVICER_COMERCIAL", "ESTRATEGIA",
    ]
    assert [row[2] for row in payload[0]["filas"][1:]] == ["Anticipa"] * 5
    assert [row[3] for row in payload[0]["filas"][1:]] == ["VAyS"] * 5
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["cruzar_n"] == 2
    assert refs[0]["cruzar"]["desde"] == "paso:12"
    dumped = json.dumps(refs)
    assert "Anticipa" not in dumped
    assert "6674" not in dumped


def test_hydrate_hojas_ref_cruzar_missing_key_lists_columns(db):
    run = _run(db)
    _store_ok_filas(db, run, 12, _perimetro_filas(["6674"]), tool="excel_rango")
    _store_ok_filas(db, run, 13, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:13",
            "cruzar": {
                "desde": "paso:12",
                "clave_izq": "NO_EXISTE",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["ESTRATEGIA"],
            },
        }],
    })
    assert err and "NO_EXISTE" in err
    assert "columnas disponibles:" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_hojas_ref_cruzar_unmatched_leaves_empty(db):
    run = _run(db)
    _store_ok_filas(
        db, run, 12,
        [{"ID_ACTIVO_SAREB": "9999", "ESTRATEGIA": "VAyS"}],
        tool="excel_rango",
    )
    _store_ok_filas(db, run, 13, _bucket_filas(["6674", "9999"]), tool="query_bucket_vays")
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:13",
            "cruzar": {
                "desde": "paso:12",
                "clave_izq": "ID_SAREB",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["ESTRATEGIA"],
            },
            "columnas": ["ID_SAREB", "ESTRATEGIA"],
        }],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert payload[0]["filas"][1][0] == "6674"
    assert payload[0]["filas"][1][1] in (None, "")
    assert payload[0]["filas"][2][1] == "VAyS"
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["cruzar_sin_pareja"] == 1


def test_hydrate_hojas_ref_cruzar_sin_ninguna_pareja_es_error(db):
    run = _run(db)
    _store_ok_filas(
        db, run, 12,
        [{"ID_ACTIVO_SAREB": "9999", "ESTRATEGIA": "VAyS"}],
        tool="excel_rango",
    )
    _store_ok_filas(db, run, 13, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:13",
            "cruzar": {
                "desde": "paso:12",
                "clave_izq": "ID_SAREB",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["ESTRATEGIA"],
            },
        }],
    })
    assert err and "ninguna fila cruza" in err
    assert "'6674'" in err and "'9999'" in err
    assert HOJAS_PAYLOAD_KEY not in args


def _anexo1_rango(ids: list[int]) -> list[list]:
    """excel_rango leído desde A5 de un Anexo1: matriz, IDs numéricos y columnas duplicadas a la derecha."""
    filas = [[
        "ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA",
        None, None, None, "ID_ACTIVO_SAREB", "ESTRATEGIA",
    ]]
    for n, i in enumerate(ids):
        estrategia = ("A12", "A14", "B14")[n % 3]
        filas.append([i, "SMO Anticipa-Aliseda", estrategia, None, None, f"'{i}',", None, None])
    filas.append([None] * 8)
    return filas


def _bucket_devays(ids: list[str]) -> list[dict]:
    buckets = ["OCUPADOS NO VULNERABLES", "ALQUILADOS", "SIN TTPP JURÍDICA"]
    return [
        {
            "ID_SAREB": i,
            "ID_PRINEX": 1000 + n,
            "COD_INMUEBLE_COMPLETO": f"VI-000-042-{n:03d}-{n:03d}",
            "DES_BUCKET_BALANCE": buckets[n % 3],
            "DES_SUBBUCKET_BALANCE": "SUB",
            "COD_CONTRATO": "Sin contrato",
            "Activos_contrato": 0,
            "activos_asociados_pendiente_incluir": "",
            "RESERVADO": "Falso",
            "DS_VAYS": "DEFINITIVO",
            "Deuda_contrato": None,
            "CD_PROMOCION_PRNX": 4000 + n,
        }
        for n, i in enumerate(ids)
    ]


_BUCKET_COLS = [
    "ID_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA", "COD_INMUEBLE_COMPLETO",
    "DES_BUCKET_BALANCE", "DES_SUBBUCKET_BALANCE", "COD_CONTRATO", "Activos_contrato",
    "activos_asociados_pendiente_incluir", "RESERVADO", "DS_VAYS", "Deuda_contrato",
    "CD_PROMOCION_PRNX",
]
_MAPA_POSESORIO = {
    "OCUPADOS NO VULNERABLES": "Ocupados",
    "OCUPADOS VULNERABLES": "Ocupados",
    "ALQUILADOS": "Alquilado",
    "COMERCIALIZADOS / PUBLICADOS": "Libre",
    "EN EJECUCIÓN": "Libre",
    "PENDIENTES DE ANÁLISIS": "Libre",
    "SIN TTPP JURÍDICA": "Ocupados -1ª regularización de la posesión (EH)",
}


def test_bucket_arrastra_servicer_y_estrategia_desde_anexo1_numerico(db):
    """Anexo1 con IDs enteros y cabeceras repetidas; bucket con IDs texto. Cruza y ordena."""
    run = _run(db)
    ids = [351568, 14001316, 168016]
    _store_ok_filas(db, run, 7, _anexo1_rango(ids), tool="excel_rango")
    _store_ok_filas(db, run, 9, _bucket_devays([str(i) for i in ids]))
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_trabajo_vays.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:9",
            "cruzar": {
                "desde": "paso:7",
                "clave_izq": "ID_SAREB",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["DES_SERVICER_COMERCIAL", "ESTRATEGIA"],
            },
            "columnas": _BUCKET_COLS,
            "cabecera_fila": 5,
        }],
    })
    assert err is None, err
    filas = json.loads(args[HOJAS_PAYLOAD_KEY])[0]["filas"]
    assert filas[0] == _BUCKET_COLS
    assert [r[1] for r in filas[1:]] == ["SMO Anticipa-Aliseda"] * 3
    assert [r[2] for r in filas[1:]] == ["A12", "A14", "B14"]
    assert json.loads(args["hojas_ref"])[0]["cruzar_sin_pareja"] == 0


def test_stock_quita_columnas_y_deriva_estado_posesorio_por_mapa(db):
    run = _run(db)
    ids = [351568, 14001316, 168016]
    _store_ok_filas(db, run, 7, _anexo1_rango(ids), tool="excel_rango")
    _store_ok_filas(db, run, 9, _bucket_devays([str(i) for i in ids]))
    db.flush()
    stock_cols = [c for c in _BUCKET_COLS if c not in ("COD_INMUEBLE_COMPLETO", "DS_VAYS", "CD_PROMOCION_PRNX")]
    stock_cols.append("Estado Posesorio")
    args, err = hydrate_tool_args(db, run, {
        "nombre": "20260901_AA_STOCK.xlsx",
        "hojas_ref": [{
            "hoja": "Stock",
            "desde": "paso:9",
            "cruzar": {
                "desde": "paso:7",
                "clave_izq": "ID_SAREB",
                "clave_der": "ID_ACTIVO_SAREB",
                "traer": ["DES_SERVICER_COMERCIAL", "ESTRATEGIA"],
            },
            "derivadas": [{"nombre": "Estado Posesorio", "de": "DES_BUCKET_BALANCE", "mapa": _MAPA_POSESORIO}],
            "columnas": stock_cols,
        }],
    })
    assert err is None, err
    filas = json.loads(args[HOJAS_PAYLOAD_KEY])[0]["filas"]
    assert len(filas[0]) == 11
    assert filas[0][-1] == "Estado Posesorio"
    assert [r[-1] for r in filas[1:]] == [
        "Ocupados", "Alquilado", "Ocupados -1ª regularización de la posesión (EH)",
    ]
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["derivadas_n"] == 1
    assert "Ocupados" not in json.dumps(refs[0].get("filas_entrada", ""))


def test_stock_mapa_incompleto_no_estima(db):
    run = _run(db)
    _store_ok_filas(db, run, 9, _bucket_devays(["1", "2", "3"]))
    db.flush()
    mapa = {k: v for k, v in _MAPA_POSESORIO.items() if k != "ALQUILADOS"}
    args, err = hydrate_tool_args(db, run, {
        "nombre": "stock.xlsx",
        "hojas_ref": [{
            "hoja": "Stock",
            "desde": "paso:9",
            "derivadas": [{"nombre": "Estado Posesorio", "de": "DES_BUCKET_BALANCE", "mapa": mapa}],
            "columnas": ["ID_SAREB", "Estado Posesorio"],
        }],
    })
    assert err and "no tiene traducción" in err
    assert "'ALQUILADOS'" in err
    assert HOJAS_PAYLOAD_KEY not in args


def test_hydrate_rechaza_columnas_que_tiran_derivadas(db):
    run = _run(db)
    _store_ok_filas(db, run, 12, _julio_bucket_filas()[:1])
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "tubo.xlsx",
        "hojas_ref": [{
            "hoja": "Tubo",
            "desde": "paso:12",
            "columnas": ["CD_PROMOCION_PRNX", "COD_INMUEBLE_COMPLETO"],
            "derivadas": _TUBO_DERIVADAS,
        }],
    })
    assert err and "derivadas" in err
    assert "PROYECTO" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_layout_encabezado_desde_otro_paso(db):
    run = _run(db)
    bloque = [
        ["Particularidades"],
        ["Plazo:", "2026-10-01"],
        [None, None],
        [None, None],
    ]
    _store_ok_filas(db, run, 9, bloque, tool="excel_rango")
    _store_ok_filas(db, run, 12, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_trabajo_vays.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:12",
            "cabecera_fila": 5,
            "encabezado": {"desde": "paso:9", "filas": 4},
        }],
    })
    assert err is None
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    hoja = payload[0]
    assert hoja["cabecera_fila"] == 5
    assert hoja["encabezado"][0][0] == "Particularidades"
    assert hoja["encabezado"][1][1] == "2026-10-01"
    assert "formato_fecha" not in hoja
    assert hoja["filas"][0][0] == "ID_SAREB"
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["cabecera_fila"] == 5
    assert refs[0]["encabezado"]["desde"] == "paso:9"
    assert "formato_fecha" not in refs[0]


def test_hydrate_formato_fecha_pasa_al_payload(db):
    run = _run(db)
    bloque = [["Particularidades"], ["Plazo:", "2026-10-01"], [None], [None]]
    _store_ok_filas(db, run, 9, bloque, tool="excel_rango")
    _store_ok_filas(db, run, 12, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_trabajo_vays.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:12",
            "cabecera_fila": 5,
            "encabezado": {"desde": "paso:9", "filas": 4},
            "formato_fecha": "DD/MM/YYYY",
        }],
    })
    assert err is None, err
    payload = json.loads(args[HOJAS_PAYLOAD_KEY])
    assert payload[0]["formato_fecha"] == "DD/MM/YYYY"
    assert payload[0]["encabezado"][1][1] == "2026-10-01"
    refs = json.loads(args["hojas_ref"])
    assert refs[0]["formato_fecha"] == "DD/MM/YYYY"


def test_hydrate_formato_fecha_invalido(db):
    run = _run(db)
    _store_ok_filas(db, run, 12, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "x.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:12",
            "formato_fecha": {"DD/MM/YYYY": True},
        }],
    })
    assert err and "formato_fecha" in err
    assert HOJAS_PAYLOAD_KEY not in _args


def test_hydrate_encabezado_paso_inexistente(db):
    run = _run(db)
    _store_ok_filas(db, run, 12, _bucket_filas(["6674"]), tool="query_bucket_vays")
    db.flush()
    _args, err = hydrate_tool_args(db, run, {
        "nombre": "excel_trabajo_vays.xlsx",
        "hojas_ref": [{
            "hoja": "Bucket",
            "desde": "paso:12",
            "cabecera_fila": 5,
            "encabezado": {"desde": "paso:9", "filas": 4},
        }],
    })
    assert err is not None
    assert err.startswith("encabezado:")
    assert "paso 9" in err
    assert not err.startswith("el paso 12:")
