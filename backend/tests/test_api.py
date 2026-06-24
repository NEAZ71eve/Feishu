from app.models import Department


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


def test_cors_allows_configured_origin(client):
    # 默认 cors_origin_list = ["http://localhost:5173"]，匹配的 origin 应被回显。
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert r.headers.get("access-control-allow-credentials") == "true"


def test_cors_rejects_unknown_origin(client):
    # 未列入的 origin 不应回显 allow-origin（收敛跨域面）。
    r = client.get("/health", headers={"Origin": "http://evil.local"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") is None


def test_webhook_returns_401_on_unsigned_body_when_encrypt_key_configured():
    """端到端：配置 encrypt_key 后，未签名请求打到 /api/bot/webhook 应回 401，
    而非放行触发机器人。验证 bot.py 的 PermissionError→401 包装（此前未覆盖）。"""
    from unittest.mock import MagicMock
    from fastapi.testclient import TestClient
    from app.api.deps import get_db, get_provider
    from app.config import Settings
    from app.feishu.real import RealProvider
    from app.main import create_app

    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="mykey", jwt_secret="strong-secret")
    app = create_app()
    # 401 路径不触库：db 用 MagicMock 占位；provider 用配了 encrypt_key 的 RealProvider，
    # 未签名请求应抛 PermissionError，被 bot.webhook 捕获转 401。
    def _fake_db():
        yield MagicMock()
    app.dependency_overrides[get_db] = _fake_db
    app.dependency_overrides[get_provider] = lambda: RealProvider(s)
    client = TestClient(app)
    r = client.post("/api/bot/webhook", content=b'{"type":"url_verification","challenge":"x"}')
    assert r.status_code == 401
