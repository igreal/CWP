"""Compatibilidad SQL portable (SQL Server no implementa ILIKE de PostgreSQL)."""
from __future__ import annotations

from sqlalchemy import ColumnElement, func


def ci_like(column, pattern: str) -> ColumnElement[bool]:
    """LIKE case-insensitive: LOWER(col) LIKE lower(pattern)."""
    return func.lower(column).like(pattern.lower())


def bool_eq(column, value: bool) -> ColumnElement[bool]:
    """Igualdad booleana portable.

    ``column.is_(True)`` / ``is_(False)`` compilan a ``IS 1`` / ``IS 0``.
    SQL Server solo admite ``IS NULL``; eso tumba el Centro de mando (500).
    ``== True`` genera ``= 1``, que sí es T-SQL válido.
    """
    return column == bool(value)  # noqa: E712
