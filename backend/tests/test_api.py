import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.feishu.mock import MockProvider
from app.main import create_app
from app.models import Department
from app.services.sync_service import sync_contacts


@pytest.fixture
def client(db_session, monkeypatch):
    from app.api import deps

    # FastAPI's `Depends(fn)` captures the function reference at route
    # registration time (inside create_app() below). Monkeypatching the module
    # attribute afterwards does NOT propagate to the already-registered routes.
    # So for the FastAPI layer we use `app.dependency_overrides` keyed by the
    # ORIGINAL function references (captured here before any monkeypatch).
    orig_get_db = deps.get_db
    orig_get_provider = deps.get_provider

    app = create_app()

    def _test_db():
        yield db_session

    app.dependency_overrides[orig_get_db] = _test_db
    app.dependency_overrides[orig_get_provider] = lambda: MockProvider()

    # Also rebind module attrs so direct calls inside tests (e.g.
    # `next(dmod.get_db())` in test_search_returns_hits) resolve to the test db.
    monkeypatch.setattr(deps, "get_db", _test_db)
    monkeypatch.setattr(deps, "get_provider", lambda: MockProvider())

    # sync_contacts seeds departments d1/d2 and users u1..u5. Note: the brief
    # also re-adds Department(d1) here, but sync_contacts already created d1
    # (MockProvider.list_departments returns d1) and feishu_dept_id is unique,
    # so that re-add would raise IntegrityError. Omitted as a minimal fix.
    sync_contacts(db_session, MockProvider())
    db_session.commit()
    return TestClient(app)


def _login(client):
    r = client.get("/api/auth/login?code=code")
    assert r.status_code == 200
    return r.json()["token"]


def test_auth_login_returns_token(client):
    tok = _login(client)
    assert isinstance(tok, str)


def test_search_requires_auth(client):
    r = client.get("/api/search?q=请假")
    assert r.status_code == 401


def test_search_returns_hits(client):
    tok = _login(client)
    # 注入一篇文档
    from app.models import Document
    import app.api.deps as dmod
    db = next(dmod.get_db())
    d1 = db.query(Department).first()
    db.add(Document(feishu_doc_token="x", feishu_doc_type="docx", title="请假流程",
                    content_text="请假说明", feishu_url="u",
                    owner_dept_id=d1.id, visible_dept_ids=[], sync_status="ok"))
    db.commit()
    r = client.get("/api/search?q=请假", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert len(r.json()["hits"]) == 1


def test_admin_requires_admin(client, monkeypatch):
    # u1 非超管：确保环境里没有把 u1 设为超管（依赖默认空值；
    # test_admin_folder_as_admin 的 setenv 会被 monkeypatch 自动还原）。
    monkeypatch.delenv("SUPER_ADMIN_FEISHU_USER_IDS", raising=False)
    tok = _login(client)
    r = client.post("/api/admin/folders", headers={"Authorization": f"Bearer {tok}"},
                    json={"feishu_folder_token": "root", "name": "root"})
    assert r.status_code == 403


def test_admin_folder_as_admin(client, monkeypatch):
    # 临时把 u1 设为超管。get_settings() 每次返回新的 Settings() 并实时读取
    # 环境变量，而路由的 Depends(get_settings) 捕获的是原始函数引用，故
    # monkeypatch.setattr(deps, "get_settings", ...) 不会传播到已注册路由。
    # 改用环境变量：原始 get_settings() 会读到 SUPER_ADMIN_FEISHU_USER_IDS=u1。
    monkeypatch.setenv("SUPER_ADMIN_FEISHU_USER_IDS", "u1")
    tok = _login(client)
    r = client.post("/api/admin/folders", headers={"Authorization": f"Bearer {tok}"},
                    json={"feishu_folder_token": "root", "name": "root"})
    assert r.status_code == 200
