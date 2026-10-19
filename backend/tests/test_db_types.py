"""Tipos y baseline Alembic para SQL Server."""
import uuid
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Boolean, Column, MetaData, Table
from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateTable

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON, _coerce_guid
import app.models  # noqa: F401

BACKEND = Path(__file__).resolve().parents[1]


def test_alembic_revisions_have_no_postgres_types():
    """Las migraciones son portables: tipos vía db_types, nunca tipos de un dialecto.

    Se admite `postgresql_where` (índice parcial equivalente a `mssql_where`).
    """
    versions = BACKEND / "alembic" / "versions"
    text = "\n".join(path.read_text(encoding="utf-8") for path in versions.glob("*.py"))
    assert "postgresql" not in text.lower().replace("postgresql_where", "")
    assert "JSONB" not in text
    assert "from app.core.db_types import GUID" in text


def test_oauth_provider_id_uses_filtered_unique_index():
    """SQL Server no admite varios NULL en UNIQUE; el índice debe ser filtrado."""
    source = (BACKEND / "alembic" / "versions" / "014_oauth_fields.py").read_text(encoding="utf-8")
    assert "mssql_where" in source
    assert "oauth_provider_id IS NOT NULL" in source
    assert "create_unique_constraint" not in source
    assert "NotImplementedError" in source


def test_alembic_linear_history():
    cfg = Config(str(BACKEND / "alembic.ini"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["027_departamentos"]
    assert script.get_revision("025_mensajeria").down_revision == "024_spider"
    assert script.get_revision("024_spider").down_revision == "023_expedientes"
    assert script.get_revision("023_expedientes").down_revision == "022_tareas_programadas"
    assert script.get_revision("022_tareas_programadas").down_revision == "021_multiempresa"
    assert script.get_revision("021_multiempresa").down_revision == "020_org_processes"
    assert script.get_revision("020_org_processes").down_revision == "019_agent_llm_deployment"
    rev19 = script.get_revision("019_agent_llm_deployment")
    assert rev19.down_revision == "018_platform_runtime_settings"
    rev18 = script.get_revision("018_platform_runtime_settings")
    assert rev18.down_revision == "017_run_file_source_path"
    rev17 = script.get_revision("017_run_file_source_path")
    assert rev17.down_revision == "016_fix_gpt54mini_price"
    rev16 = script.get_revision("016_fix_gpt54mini_price")
    assert rev16.down_revision == "015_llm_usage"
    rev15 = script.get_revision("015_llm_usage")
    assert rev15.down_revision == "014_oauth_fields"
    rev14 = script.get_revision("014_oauth_fields")
    assert rev14.down_revision == "013_owner_user_id"
    rev13 = script.get_revision("013_owner_user_id")
    assert rev13.down_revision == "012_skill_done_when"
    rev12 = script.get_revision("012_skill_done_when")
    assert rev12.down_revision == "011_skill_areas"
    rev11 = script.get_revision("011_skill_areas")
    assert rev11.down_revision == "010_conversation_files"
    rev10 = script.get_revision("010_conversation_files")
    assert rev10.down_revision == "009_knowledge_areas"
    rev9 = script.get_revision("009_knowledge_areas")
    assert rev9.down_revision == "008_run_pause_close"
    rev8 = script.get_revision("008_run_pause_close")
    assert rev8.down_revision == "007_rename_operador_npl"
    rev7 = script.get_revision("007_rename_operador_npl")
    assert rev7.down_revision == "006_mcp_tool_governance_default"
    rev6 = script.get_revision("006_mcp_tool_governance_default")
    assert rev6.down_revision == "005_run_files"
    rev5 = script.get_revision("005_run_files")
    assert rev5.down_revision == "004_agent_run_dry_run"
    rev4 = script.get_revision("004_agent_run_dry_run")
    assert rev4.down_revision == "003_agent_runs"
    rev3 = script.get_revision("003_agent_runs")
    assert rev3.down_revision == "002_varchar_to_nvarchar"
    rev = script.get_revision("002_varchar_to_nvarchar")
    assert rev.down_revision == "001_initial_schema"
    base = script.get_revision("001_initial_schema")
    assert base.down_revision is None


def test_guid_and_json_resolve_per_dialect():
    """La portabilidad doble dialecto (restricción del encargo) no debe volver a romperse."""
    from sqlalchemy.dialects import postgresql, sqlite

    table = Table(
        "dialect_probe",
        MetaData(),
        Column("id", GUID(), primary_key=True),
        Column("payload", PortableJSON(), nullable=False),
    )
    pg_sql = str(CreateTable(table).compile(dialect=postgresql.dialect()))
    assert "UUID" in pg_sql.upper()
    assert "JSONB" in pg_sql.upper()
    lite_sql = str(CreateTable(table).compile(dialect=sqlite.dialect()))
    assert "CHAR(36)" in lite_sql.upper()


def test_guid_coerces_uuid_to_str():
    uid = uuid.uuid4()
    assert _coerce_guid(uid) == str(uid)
    assert _coerce_guid(str(uid)) == str(uid)
    assert _coerce_guid(None) is None


def test_guid_type_decorator_roundtrip():
    guid_col = GUID()
    uid = uuid.uuid4()
    assert guid_col.process_result_value(uid, None) == str(uid)
    assert guid_col.process_bind_param(uid, None) == str(uid)


def test_types_compile_on_mssql():
    table = Table(
        "mssql_probe",
        MetaData(),
        Column("id", GUID(), primary_key=True),
        Column("payload", PortableJSON(), nullable=False),
        Column("flag", Boolean(), nullable=False),
    )
    sql = str(CreateTable(table).compile(dialect=mssql.dialect()))
    assert "UNIQUEIDENTIFIER" in sql.upper()
    assert "JSONB" not in sql.upper()
    assert "UUID" not in sql.upper()


def test_boolean_filter_compiles_on_mssql():
    """SQL Server no admite ``IS 1``; debe generarse ``= 1``."""
    from sqlalchemy import select

    from app.models.agent import Agent

    stmt = select(Agent).where(Agent.enabled == True)  # noqa: E712
    sql = str(stmt.compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "IS 1" not in sql.upper()
    assert "= 1" in sql


def test_bool_eq_and_dashboard_filters_compile_on_mssql():
    """``.is_(False)`` genera ``IS 0`` (500 en PRO). El dashboard debe usar ``= 0``."""
    from sqlalchemy import select

    from app.core.sql_compat import bool_eq
    from app.models.agent import Agent
    from app.models.agent_run import AgentRun
    from app.models.llm_usage import LlmUsageEvent

    is_false_sql = str(
        select(LlmUsageEvent.id)
        .where(LlmUsageEvent.dry_run.is_(False))
        .compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True})
    )
    assert "IS 0" in is_false_sql.upper()

    for clause in (
        bool_eq(LlmUsageEvent.dry_run, False),
        bool_eq(AgentRun.dry_run, False),
        bool_eq(Agent.enabled, True),
    ):
        sql = str(select(1).where(clause).compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
        assert "IS 0" not in sql.upper()
        assert "IS 1" not in sql.upper()


def test_ci_like_compiles_on_mssql():
    """SQL Server no tiene ILIKE; debe ser LOWER(col) LIKE LOWER(pattern)."""
    from sqlalchemy import select

    from app.core.sql_compat import ci_like
    from app.models.user import User

    stmt = select(User).where(ci_like(User.email, "%CWP%"))
    sql = str(stmt.compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "ILIKE" not in sql.upper()
    assert "LIKE" in sql.upper()
    assert "lower(users.email)" in sql.lower()


def test_models_ddl_compiles_on_mssql():
    dialect = mssql.dialect()
    rendered = [str(CreateTable(table).compile(dialect=dialect)) for table in Base.metadata.sorted_tables]
    sql = "\n".join(rendered)
    assert "JSONB" not in sql.upper()
    assert "UNIQUEIDENTIFIER" in sql.upper()
    assert "NVARCHAR" in sql.upper()
    assert "roles" in sql
    assert "agent_access" in sql
    assert "conversation_files" in sql
    assert "llm_usage_events" in sql
    assert "llm_price_versions" in sql
