import pytest

from app.config import Settings
from app.feishu.mock import MockProvider
from app.models import Department, User
from app.services.auth_service import (
    decode_token,
    login_with_code,
    make_token,
)


def _seed_dept(db_session):
    d = Department(feishu_dept_id="d1", name="工程部", path="/工程部")
    db_session.add(d)
    db_session.commit()
    return d


def test_login_creates_user(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    assert user.feishu_user_id == "u1"
    assert user.name == "张三"
    assert user.active is True


def test_login_inactive_user_blocked(db_session, monkeypatch):
    d = _seed_dept(db_session)
    # Seed an existing INACTIVE user u5 (离职). The brief's UserInfo has no
    # `active` field, so login_with_code can only block when the local User
    # row already exists with active=False. Without this seed the upsert path
    # would create u5 with active=True and the block would never trigger.
    db_session.add(User(feishu_user_id="u5", name="钱七", dept_id=d.id, active=False))
    db_session.commit()

    p = MockProvider()
    # u5 是离职用户
    monkeypatch.setattr(
        p,
        "exchange_oauth",
        lambda code: type(
            "U",
            (),
            {"feishu_user_id": "u5", "name": "钱七", "dept_id": "d1"},
        )(),
    )
    with pytest.raises(PermissionError):
        login_with_code(db_session, p, "code")


def test_make_and_decode_token(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    s = Settings()
    tok = make_token(user, s)
    payload = decode_token(tok, s)
    assert payload["sub"] == "u1"


def test_super_admin_flag(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    s = Settings(super_admin_feishu_user_ids="u1")
    tok = make_token(user, s)
    payload = decode_token(tok, s)
    assert payload["is_admin"] is True
