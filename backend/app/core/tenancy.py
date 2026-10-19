"""Multiempresa: contexto de empresa (tenant) y aislamiento automático de datos.

Modelo: esquema compartido. Cada tabla de negocio lleva ``tenant_id`` (mixin
``TenantScoped``). Tres capas de aislamiento:

1. **ORM** (siempre): toda consulta ORM sobre una clase ``TenantScoped`` recibe
   ``WHERE tenant_id = <empresa actual>`` (``with_loader_criteria``), también los
   UPDATE/DELETE masivos. Los objetos nuevos reciben el ``tenant_id`` actual.
2. **Fail-closed**: consultar una tabla de empresa sin contexto de empresa lanza
   ``TenantContextError``. Los procesos de plataforma (arranque, ticker, superadmin)
   entran explícitamente con ``tenant_scope(id)`` o ``system_scope()``.
3. **PostgreSQL RLS** (defensa en profundidad): cada transacción fija
   ``app.tenant_id``/``app.bypass_rls`` y las políticas de la migración 021 filtran
   también el SQL que no pase por el ORM.

El contexto vive en ``contextvars``: lo fija el middleware por petición (subdominio,
cabecera o empresa por defecto) y se propaga a hilos y tareas de FastAPI.
"""
from __future__ import annotations

import contextvars
import uuid
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import Column, ForeignKey, event, or_, text
from sqlalchemy.orm import Session, declared_attr, with_loader_criteria

from app.core.db_types import GUID

_current_tenant: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("cwp_tenant_id", default=None)
_system: contextvars.ContextVar[bool] = contextvars.ContextVar("cwp_system_scope", default=False)
# CWP 5.0 · departamento dentro de la empresa. None = vista de empresa (procesos internos,
# superadmin sin departamento elegido): sin filtro de departamento.
_current_department: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "cwp_department_id", default=None
)


class TenantContextError(RuntimeError):
    """Acceso a datos de empresa sin empresa seleccionada (fail-closed)."""


# ─────────────────────────── contexto ───────────────────────────


def current_tenant_id() -> Optional[str]:
    return _current_tenant.get()


def require_tenant_id() -> str:
    tid = _current_tenant.get()
    if not tid:
        raise TenantContextError("Operación de empresa sin empresa seleccionada")
    return tid


def in_system_scope() -> bool:
    return _system.get()


def set_current_tenant(tenant_id: Optional[str]) -> contextvars.Token:
    return _current_tenant.set(str(tenant_id) if tenant_id else None)


def reset_current_tenant(token: contextvars.Token) -> None:
    _current_tenant.reset(token)


@contextmanager
def tenant_scope(tenant_id: str, department_id: Optional[str] = None) -> Iterator[str]:
    """Ejecuta el bloque dentro de una empresa (procesos en segundo plano, scripts).

    Sin ``department_id`` se conserva el departamento actual si ya se estaba en esa misma
    empresa (hilos que heredan el contexto); al entrar en otra empresa, vista de empresa.
    """
    if department_id is None and _current_tenant.get() == str(tenant_id):
        department_id = _current_department.get()
    tok = _current_tenant.set(str(tenant_id))
    sys_tok = _system.set(False)
    dep_tok = _current_department.set(str(department_id) if department_id else None)
    try:
        yield str(tenant_id)
    finally:
        _current_department.reset(dep_tok)
        _system.reset(sys_tok)
        _current_tenant.reset(tok)


@contextmanager
def system_scope() -> Iterator[None]:
    """Acceso de plataforma a todas las empresas (sin filtro). Solo código de plataforma."""
    tok = _system.set(True)
    ten = _current_tenant.set(None)
    dep = _current_department.set(None)
    try:
        yield
    finally:
        _current_department.reset(dep)
        _current_tenant.reset(ten)
        _system.reset(tok)


# ─────────────────────────── departamentos (CWP 5.0) ───────────────────────────


def current_department_id() -> Optional[str]:
    return _current_department.get()


def set_current_department(department_id: Optional[str]) -> contextvars.Token:
    return _current_department.set(str(department_id) if department_id else None)


def reset_current_department(token: contextvars.Token) -> None:
    _current_department.reset(token)


@contextmanager
def department_scope(department_id: Optional[str]) -> Iterator[Optional[str]]:
    """Dentro de la empresa actual, limita el bloque a un departamento (None = vista de empresa)."""
    tok = _current_department.set(str(department_id) if department_id else None)
    try:
        yield _current_department.get()
    finally:
        _current_department.reset(tok)


@contextmanager
def company_scope() -> Iterator[None]:
    """Vista de empresa: sin filtro de departamento (mantiene la empresa)."""
    tok = _current_department.set(None)
    try:
        yield
    finally:
        _current_department.reset(tok)


# ─────────────────────────── mixin ───────────────────────────


def _default_tenant_id() -> str:
    tid = _current_tenant.get()
    if not tid:
        raise TenantContextError("No se puede crear un registro de empresa sin empresa seleccionada")
    return tid


class TenantScoped:
    """Mixin: columna tenant_id (obligatoria, indexada) y aislamiento automático."""

    @declared_attr
    def tenant_id(cls):  # noqa: N805
        return Column(
            GUID(),
            ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
            default=_default_tenant_id,
        )


def _department_fk():
    return Column(
        GUID(),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )


class DepartmentScoped:
    """Mixin (CWP 5.0): dato propio de un departamento. Solo lo ve su departamento.

    Con departamento en contexto: ``WHERE department_id = <depto actual>``. Sin departamento
    (vista de empresa) no se filtra. Al crear sin departamento se asigna el departamento por
    defecto de la empresa.
    """

    @declared_attr
    def department_id(cls):  # noqa: N805
        return _department_fk()


class DepartmentShared:
    """Mixin (CWP 5.0): dato de departamento o general de la empresa (department_id NULL).

    Lo general lo ven todos los departamentos; lo de un departamento, solo ese. Solo el
    conocimiento usa este modo («entre departamentos solo se comparte el conocimiento general»).
    Para crear un registro general: ``mark_general(obj)`` antes de añadirlo.
    """

    @declared_attr
    def department_id(cls):  # noqa: N805
        return _department_fk()


class DepartmentRouted:
    """Mixin (CWP 5.0): mensaje entre departamentos. Lo ven el de origen y el de destino."""

    @declared_attr
    def department_id(cls):  # noqa: N805
        return _department_fk()

    @declared_attr
    def target_department_id(cls):  # noqa: N805
        return Column(GUID(), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)


_DEPT_MIXINS = (DepartmentScoped, DepartmentShared, DepartmentRouted)


def mark_general(obj):
    """Marca un registro DepartmentShared como general de la empresa (sin departamento)."""
    obj.department_id = None
    obj.__dict__["_cwp_general"] = True
    return obj


_default_dept_cache: dict[str, str] = {}


def invalidate_department_cache(tenant_id: Optional[str] = None) -> None:
    if tenant_id:
        _default_dept_cache.pop(str(tenant_id), None)
    else:
        _default_dept_cache.clear()


def _default_department_id(session: Session, tenant_id: str) -> Optional[str]:
    tid = str(tenant_id)
    if tid in _default_dept_cache:
        return _default_dept_cache[tid]
    try:
        row = session.connection().execute(
            text(
                "SELECT id FROM departments WHERE tenant_id = :t "
                "ORDER BY is_default DESC, sort_order, created_at LIMIT 1"
            ),
            {"t": tid},
        ).first()
    except Exception:  # noqa: BLE001 — tabla aún no migrada
        return None
    if row is None:
        return None
    _default_dept_cache[tid] = str(row[0])
    return _default_dept_cache[tid]


# ─────────────────────────── eventos de sesión ───────────────────────────


_scoped_tables_cache: set[str] = set()


def _scoped_table_names() -> set[str]:
    if not _scoped_tables_cache:
        from app.core.database import Base

        for mapper in Base.registry.mappers:
            if issubclass(mapper.class_, TenantScoped):
                _scoped_tables_cache.add(mapper.local_table.name)
        for name, table in Base.metadata.tables.items():
            if "tenant_id" in table.c and name not in ("tenant_memberships", "billing_events"):
                _scoped_tables_cache.add(name)
    return _scoped_tables_cache


def _tenant_classes_in(state) -> bool:
    try:
        for mapper in state.all_mappers:
            if issubclass(mapper.class_, TenantScoped):
                return True
        from sqlalchemy.sql.util import find_tables

        names = _scoped_table_names()
        for t in find_tables(state.statement, include_aliases=True, include_crud=True, include_joins=True):
            if getattr(t, "name", None) in names:
                return True
    except Exception:  # noqa: BLE001 — sentencias sin tablas reconocibles
        return False
    return False


def _sync_rls(session: Session) -> None:
    """Si el contexto cambió dentro de una transacción abierta, se reajusta RLS."""
    want = (_current_tenant.get() or "", "on" if _system.get() else "off", _current_department.get() or "")
    if session.info.get("cwp_rls") == want:
        return
    try:
        conn = session.connection()
    except Exception:  # noqa: BLE001
        return
    if conn.dialect.name != "postgresql":
        return
    conn.execute(
        text(
            "SELECT set_config('app.tenant_id', :t, true), set_config('app.bypass_rls', :b, true), "
            "set_config('app.department_id', :d, true)"
        ),
        {"t": want[0], "b": want[1], "d": want[2]},
    )
    session.info["cwp_rls"] = want


@event.listens_for(Session, "do_orm_execute")
def _scope_orm_execute(state) -> None:
    if state.session.in_transaction() and "cwp_rls" in state.session.info:
        _sync_rls(state.session)
    if not (state.is_select or state.is_update or state.is_delete):
        return
    if state.execution_options.get("cwp_skip_tenant_filter") or _system.get():
        return
    tid = _current_tenant.get()
    if tid is None:
        if not _tenant_classes_in(state):
            return
        if state.is_select:
            raise TenantContextError(
                "Consulta de datos de empresa sin empresa seleccionada (usa tenant_scope o system_scope)"
            )
        # UPDATE/DELETE masivos sin empresa: se bloquean igualmente
        raise TenantContextError("Modificación masiva sin empresa seleccionada")
    opts = [with_loader_criteria(TenantScoped, lambda cls: cls.tenant_id == tid, include_aliases=True)]
    did = _current_department.get()
    if did and not state.execution_options.get("cwp_skip_department_filter"):
        opts += [
            with_loader_criteria(DepartmentScoped, lambda cls: cls.department_id == did, include_aliases=True),
            with_loader_criteria(
                DepartmentShared,
                lambda cls: or_(cls.department_id == did, cls.department_id.is_(None)),
                include_aliases=True,
            ),
            with_loader_criteria(
                DepartmentRouted,
                lambda cls: or_(cls.department_id == did, cls.target_department_id == did),
                include_aliases=True,
            ),
        ]
    state.statement = state.statement.options(*opts)


@event.listens_for(Session, "before_flush")
def _assign_tenant_on_flush(session: Session, flush_context, instances) -> None:
    if session.info.get("cwp_rls") is not None:
        _sync_rls(session)
    tid = _current_tenant.get()
    for obj in session.new:
        if isinstance(obj, TenantScoped):
            if getattr(obj, "tenant_id", None) is None:
                if not tid:
                    raise TenantContextError(
                        f"{type(obj).__name__} sin empresa: crea los datos dentro de tenant_scope()"
                    )
                obj.tenant_id = tid
            elif tid and str(obj.tenant_id) != str(tid) and not _system.get():
                raise TenantContextError(f"{type(obj).__name__} de otra empresa en el contexto actual")
        if isinstance(obj, _DEPT_MIXINS) and getattr(obj, "department_id", None) is None:
            if obj.__dict__.get("_cwp_general"):
                continue
            did = _current_department.get()
            if not did:
                owner_tid = getattr(obj, "tenant_id", None) or tid
                did = _default_department_id(session, owner_tid) if owner_tid else None
            if did:
                obj.department_id = did
        elif isinstance(obj, DepartmentScoped) and not _system.get():
            did = _current_department.get()
            if did and str(obj.department_id) != str(did):
                raise TenantContextError(f"{type(obj).__name__} de otro departamento en el contexto actual")
    for obj in session.dirty:
        if isinstance(obj, TenantScoped) and tid and not _system.get():
            if obj.tenant_id is not None and str(obj.tenant_id) != str(tid):
                raise TenantContextError(f"Modificación de {type(obj).__name__} de otra empresa")


APP_DB_ROLE = "cwp_app"
_rls_role_cache: dict[str, bool] = {}


def _rls_role_available(connection) -> bool:
    from app.core.config import settings

    if not getattr(settings, "CWP_DB_RLS", True):
        return False
    key = str(connection.engine.url)
    if key not in _rls_role_cache:
        try:
            _rls_role_cache[key] = bool(
                connection.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": APP_DB_ROLE}).first()
            )
        except Exception:  # noqa: BLE001
            _rls_role_cache[key] = False
    return _rls_role_cache[key]


@event.listens_for(Session, "after_begin")
def _set_rls_settings(session: Session, transaction, connection) -> None:
    """PostgreSQL RLS: empresa y bypass de la transacción (set_config local)."""
    if connection.dialect.name != "postgresql":
        return
    if _rls_role_available(connection):
        # Rol sin BYPASSRLS: las políticas se aplican aunque la conexión sea de superusuario.
        connection.execute(text(f"SET LOCAL ROLE {APP_DB_ROLE}"))
    tid = _current_tenant.get() or ""
    bypass = "on" if _system.get() else "off"
    did = _current_department.get() or ""
    connection.execute(
        text(
            "SELECT set_config('app.tenant_id', :t, true), set_config('app.bypass_rls', :b, true), "
            "set_config('app.department_id', :d, true)"
        ),
        {"t": tid, "b": bypass, "d": did},
    )
    session.info["cwp_rls"] = (tid, bypass, did)


def new_id() -> str:
    return str(uuid.uuid4())
