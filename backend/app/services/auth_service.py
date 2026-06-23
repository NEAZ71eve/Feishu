from datetime import datetime, timedelta, timezone

from jose import jwt
from sqlalchemy.orm import Session

from app.config import Settings
from app.feishu.base import FeishuProvider
from app.models import Department, User


def _upsert_dept(db: Session, feishu_dept_id: str | None) -> int | None:
    if not feishu_dept_id:
        return None
    d = db.query(Department).filter_by(feishu_dept_id=feishu_dept_id).first()
    return d.id if d else None


def login_with_code(db: Session, provider: FeishuProvider, code: str) -> User:
    info = provider.exchange_oauth(code)
    user = db.query(User).filter_by(feishu_user_id=info.feishu_user_id).first()
    if user is None:
        user = User(
            feishu_user_id=info.feishu_user_id,
            name=info.name,
            dept_id=_upsert_dept(db, info.dept_id),
            active=True,
            feishu_open_id=info.feishu_open_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    if not user.active:
        raise PermissionError("用户已离职，禁止登录")
    # 同步姓名/部门
    user.name = info.name
    user.dept_id = _upsert_dept(db, info.dept_id)
    if info.feishu_open_id:
        user.feishu_open_id = info.feishu_open_id
    db.commit()
    return user


def make_token(user: User, settings: Settings) -> str:
    is_admin = user.feishu_user_id in settings.super_admin_ids
    payload = {
        "sub": user.feishu_user_id,
        "uid": user.id,
        "name": user.name,
        "is_admin": is_admin,
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str, settings: Settings) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
