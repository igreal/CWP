from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.utils.role_helpers import build_access_payload

router = APIRouter()


@router.get("/me")
async def get_my_access(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_access_payload(current_user, db)
