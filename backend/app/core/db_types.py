"""Tipos SQLAlchemy para SQL Server / Azure SQL."""
from __future__ import annotations

import uuid

from sqlalchemy import CHAR, JSON, String, Text, TypeDecorator
from sqlalchemy.dialects.mssql import NVARCHAR, UNIQUEIDENTIFIER
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB, UUID as PG_UUID
from sqlalchemy.ext.compiler import compiles


def _coerce_guid(value: object | None) -> str | None:
    """Normaliza UUID de pyodbc/SQL Server a str (consistente con defaults del ORM)."""
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return str(value)
    return str(value)


class GUID(TypeDecorator):
    """mssql → UNIQUEIDENTIFIER · postgresql → UUID · resto → CHAR(36)."""

    impl = UNIQUEIDENTIFIER
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=False))
        if dialect.name == "mssql":
            return dialect.type_descriptor(UNIQUEIDENTIFIER())
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value: object | None, dialect) -> str | None:
        return _coerce_guid(value)

    def process_result_value(self, value: object | None, dialect) -> str | None:
        return _coerce_guid(value)


class PortableJSON(TypeDecorator):
    """postgresql → JSONB · resto → JSON (en mssql compila a NVARCHAR(max))."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_JSONB())
        return dialect.type_descriptor(JSON())


@compiles(String, "mssql")
def _compile_string_mssql(type_, compiler, **kw):
    """VARCHAR no guarda Unicode (iconos, acentos fuera de la codepage)."""
    length = type_.length
    if not length:
        return "NVARCHAR(max)"
    return f"NVARCHAR({length})"


@compiles(Text, "mssql")
def _compile_text_mssql(type_, compiler, **kw):
    return "NVARCHAR(max)"


@compiles(NVARCHAR, "mssql")
def _compile_nvarchar_mssql(type_, compiler, **kw):
    length = type_.length
    if not length:
        return "NVARCHAR(max)"
    return f"NVARCHAR({length})"
