from collections.abc import Generator

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db as _get_db
from app.feishu import get_provider as _build_provider  # aliased: brief's
# `from app.feishu import get_provider` followed by `def get_provider(...)`
# would shadow the import and recurse infinitely at call time.
from app.feishu.base import FeishuProvider
from app.models import User


def get_db() -> Generator[Session, None, None]:
    yield from _get_db()


def get_provider() -> FeishuProvider:
    return _build_provider(get_settings())


def get_current_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    authorization: str = Header(default=""),
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未登录")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        from app.services.auth_service import decode_token
        payload = decode_token(token, settings)
    except JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token 无效")
    user = db.query(User).filter_by(feishu_user_id=payload["sub"]).first()
    if user is None or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户无效")
    return user


def require_admin(
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> User:
    if user.feishu_user_id not in settings.super_admin_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "需要管理员权限")
    return user
