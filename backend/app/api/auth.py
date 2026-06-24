from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider
from app.config import Settings, get_settings
from app.feishu.base import FeishuProvider
from app.schemas.auth import LoginResult
from app.services.auth_service import login_with_code, make_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login", response_model=LoginResult)
def login(
    code: str = Query(...),
    db: Session = Depends(get_db),
    provider: FeishuProvider = Depends(get_provider),
    settings: Settings = Depends(get_settings),
):
    user = login_with_code(db, provider, code)
    token = make_token(user, settings)
    return LoginResult(token=token, name=user.name,
                       is_admin=user.feishu_user_id in settings.super_admin_ids)
