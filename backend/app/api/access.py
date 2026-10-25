from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.user_preference import UserPreference
from app.utils.role_helpers import build_access_payload

router = APIRouter()


@router.get("/me")
async def get_my_access(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_access_payload(current_user, db)


def _prefs(db: Session, user_id: str) -> UserPreference:
    p = db.query(UserPreference).filter(UserPreference.user_id == str(user_id)).first()
    if p is None:
        p = UserPreference(user_id=str(user_id))
        db.add(p)
        db.flush()
    return p


def _prefs_out(p: UserPreference) -> dict[str, Any]:
    return {
        "nav_order": list(p.nav_order or []),
        "nav_favorites": list(p.nav_favorites or []),
        "sidebar_collapsed": p.sidebar_collapsed,
    }


@router.get("/me/preferencias")
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Preferencias de interfaz del usuario (menú: orden, favoritos, colapsado)."""
    return _prefs_out(_prefs(db, str(current_user.id)))


class PrefsIn(BaseModel):
    nav_order: Optional[list[str]] = None
    nav_favorites: Optional[list[str]] = None
    sidebar_collapsed: Optional[bool] = None


@router.put("/me/preferencias")
def put_my_preferences(
    data: PrefsIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = _prefs(db, str(current_user.id))
    if data.nav_order is not None:
        p.nav_order = [str(x) for x in data.nav_order][:200]
    if data.nav_favorites is not None:
        p.nav_favorites = [str(x) for x in data.nav_favorites][:50]
    if data.sidebar_collapsed is not None:
        p.sidebar_collapsed = bool(data.sidebar_collapsed)
    db.commit()
    return _prefs_out(p)
