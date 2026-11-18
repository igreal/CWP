from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, String, Text, Unicode, UnicodeText, text
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import object_session, relationship
import uuid
from datetime import datetime
from app.core.database import Base
from app.core.db_types import GUID

class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_users_oauth_provider_id",
            "oauth_provider_id",
            unique=True,
            mssql_where=text("oauth_provider_id IS NOT NULL"),
            postgresql_where=text("oauth_provider_id IS NOT NULL"),
        ),
    )
    
    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    first_name = Column(Unicode(120), nullable=True)
    last_name = Column(Unicode(120), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    phone_number = Column(String(50), nullable=True)
    push_token = Column(Text, nullable=True)
    locale = Column(String(10), default="es", nullable=True)
    avatar_url = Column(UnicodeText, nullable=True)
    bio = Column(UnicodeText, nullable=True)
    background_image = Column(String(50), default="1", nullable=True)  # 1, 2, o 3
    password_reset_required = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    auth_provider = Column(String(50), default="local", nullable=False)
    oauth_provider_id = Column(String(255), nullable=True)
    disabled_at = Column(DateTime, nullable=True)
    disabled_reason = Column(UnicodeText, nullable=True)
    disabled_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    
    is_superadmin = Column(Boolean, default=False, nullable=False)
    # CWP10 G17: jerarquía de equipo — el key user supervisa a sus subordinados
    manager_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relaciones
    disabled_by_user = relationship("User", remote_side=[id], foreign_keys=[disabled_by])
    manager = relationship("User", remote_side=[id], foreign_keys=[manager_id])

    # ── Rol en la empresa actual (multiempresa) ──────────────────────────────
    # El rol ya no vive en el usuario: un usuario puede pertenecer a varias empresas
    # con roles distintos (tenant_memberships). ``user.role_id`` devuelve el rol en la
    # empresa del contexto; asignarlo crea o actualiza su membresía en esa empresa.
    # En consultas, ``User.role_id == x`` se traduce a una subconsulta de membresía.

    @hybrid_property
    def role_id(self):
        from app.core.tenancy import current_tenant_id

        tid = current_tenant_id()
        if not tid:
            return None
        cache = self.__dict__.setdefault("_cwp_roles", {})
        if tid in cache:
            return cache[tid]
        pending = self.__dict__.get("_cwp_pending_roles", {})
        if tid in pending:
            return pending[tid]
        sess = object_session(self)
        if sess is None or self.id is None:
            return None
        from app.models.tenant import TenantMembership

        m = (
            sess.query(TenantMembership)
            .filter(TenantMembership.tenant_id == tid, TenantMembership.user_id == self.id,
                    TenantMembership.is_active.is_(True))
            .first()
        )
        cache[tid] = m.role_id if m else None
        return cache[tid]

    @role_id.setter
    def role_id(self, value):
        from app.core.tenancy import require_tenant_id

        tid = require_tenant_id()
        value = str(value) if value else None
        self.__dict__.setdefault("_cwp_roles", {})[tid] = value
        sess = object_session(self)
        if sess is not None and self.id is not None:
            from app.models.tenant import TenantMembership

            m = (
                sess.query(TenantMembership)
                .filter(TenantMembership.tenant_id == tid, TenantMembership.user_id == self.id)
                .first()
            )
            if m is None:
                from app.core.tenancy import current_department_id

                # CWP 5.0: la persona entra en el departamento desde el que se la da de alta
                sess.add(TenantMembership(tenant_id=tid, user_id=self.id, role_id=value,
                                          department_id=current_department_id()))
            else:
                m.role_id = value
                m.is_active = True
            return
        self.__dict__.setdefault("_cwp_pending_roles", {})[tid] = value

    @role_id.expression
    def role_id(cls):
        from sqlalchemy import select

        from app.core.tenancy import current_tenant_id
        from app.models.tenant import TenantMembership

        return (
            select(TenantMembership.role_id)
            .where(TenantMembership.user_id == cls.id, TenantMembership.tenant_id == current_tenant_id(),
                   TenantMembership.is_active.is_(True))
            .limit(1)
            .scalar_subquery()
        )

    @property
    def role(self):
        rid = self.role_id
        sess = object_session(self)
        if not rid or sess is None:
            return None
        from app.models.role import Role

        return sess.get(Role, rid)
    
    @property
    def display_name(self) -> str:
        """Retorna el nombre completo o email"""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        return self.email



from sqlalchemy import event as _event  # noqa: E402
from sqlalchemy.orm import Session as _Session  # noqa: E402


@_event.listens_for(_Session, "before_flush")
def _flush_pending_memberships(session, flush_context, instances) -> None:
    """Usuarios nuevos con rol asignado antes de tener id/sesión: se crea su membresía."""
    from app.models.tenant import TenantMembership

    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, User):
            continue
        pending = obj.__dict__.pop("_cwp_pending_roles", None)
        if not pending:
            continue
        if obj.id is None:
            obj.id = str(uuid.uuid4())
        from app.core.tenancy import current_department_id, current_tenant_id

        for tid, rid in pending.items():
            dept = current_department_id() if str(current_tenant_id() or "") == str(tid) else None
            session.add(TenantMembership(tenant_id=tid, user_id=obj.id, role_id=rid, department_id=dept))
