from sqlalchemy import Column, ForeignKey
from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID

class RolePermission(TenantScoped, Base):
    __tablename__ = "role_permissions"
    
    role_id = Column(GUID(), ForeignKey("roles.id"), primary_key=True)
    permission_id = Column(GUID(), ForeignKey("permissions.id"), primary_key=True)


