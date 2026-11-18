"""Setup inicial (BD limpia) + login + me. Sin seeds: primer tenant/admin vía wizard."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.security import create_token, current_user, hash_password, verify_password
from app.db import get_db
from app.models import PROFILE_ADMIN, Tenant, User

router = APIRouter(prefix="/api", tags=["auth"])


class SetupIn(BaseModel):
    empresa: str
    slug: str
    admin_email: EmailStr
    admin_name: str
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    tenant_slug: str


@router.get("/setup/status")
def setup_status(db: Session = Depends(get_db)):
    """True si la BD está vacía (sin empresas) → mostrar wizard."""
    return {"needs_setup": db.query(Tenant).count() == 0}


@router.post("/setup")
def setup(data: SetupIn, db: Session = Depends(get_db)):
    """Crea la primera empresa + admin. Solo funciona con BD limpia."""
    if db.query(Tenant).count() > 0:
        raise HTTPException(409, "Ya inicializado")
    tenant = Tenant(slug=data.slug, name=data.empresa)
    db.add(tenant)
    db.flush()
    admin = User(tenant_id=tenant.id, email=data.admin_email, name=data.admin_name,
                 password_hash=hash_password(data.password), profile=PROFILE_ADMIN)
    db.add(admin)
    db.commit()
    return {"ok": True, "tenant": tenant.slug}


@router.post("/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    tenant = db.query(Tenant).filter_by(slug=data.tenant_slug).first()
    user = (db.query(User).filter_by(email=data.email).first() if tenant else None)
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Credenciales inválidas")
    return {"token": create_token(user),
            "user": {"id": user.id, "name": user.name, "email": user.email,
                     "profile": user.profile, "tenant": tenant.slug}}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email,
            "profile": user.profile, "tenant_id": user.tenant_id,
            "manager_id": user.manager_id, "department_id": user.department_id}
