"""Auth JWT + hashing + dependencias de perfil (RF-PERF)."""
from datetime import datetime, timedelta

import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import PROFILE_ADMIN, PROFILE_KEYUSER, User

bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    payload = {
        "sub": user.id,
        "tid": user.tenant_id,
        "profile": user.profile,
        "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MIN),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if not cred:
        raise HTTPException(401, "Falta token")
    try:
        payload = jwt.decode(cred.credentials, settings.JWT_SECRET, algorithms=[settings.JWT_ALG])
    except jwt.JWTError:
        raise HTTPException(401, "Token inválido")
    user = db.get(User, payload["sub"])
    if not user:
        raise HTTPException(401, "Usuario no existe")
    return user


def require_profile(*profiles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.profile not in profiles:
            raise HTTPException(403, f"Requiere perfil {'/'.join(profiles)}")
        return user
    return dep


require_admin = require_profile(PROFILE_ADMIN)
require_keyuser = require_profile(PROFILE_ADMIN, PROFILE_KEYUSER)
