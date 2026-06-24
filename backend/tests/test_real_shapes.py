import base64
import hashlib
import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app.feishu.real import RealProvider
from app.config import Settings


def _settings():
    return Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                    jwt_secret="strong-secret")


def test_real_list_folder_docs_converts_epoch_to_iso():
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; test only patches httpx.get
    fake = {
        "data": {
            "files": [
                {"token": "tokA", "type": "docx", "name": "A",
                 "modified_time": "1717200000"},
                {"token": "tokB", "type": "sheet", "name": "B",
                 "modified_time": "1717300000000"},  # 毫秒
            ]
        }
    }
    with patch("app.feishu.real.httpx.get") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        metas = p.list_folder_docs("fld")
    assert metas[0].updated_at == datetime.fromtimestamp(1717200000, tz=timezone.utc).replace(tzinfo=None).isoformat()
    assert metas[1].updated_at == datetime.fromtimestamp(1717300000, tz=timezone.utc).replace(tzinfo=None).isoformat()
    # ingest_service 能 fromisoformat 解析（不抛）
    parsed = datetime.fromisoformat(metas[0].updated_at)
    assert parsed.year == 2024


def test_real_list_users_handles_missing_user_id():
    """真实 /contact/v3/users 在应用通讯录权限不足时仅返回 open_id/union_id，
    缺 user_id/name/department_ids/status——list_users 不得 KeyError，应回退 open_id。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST
    fake = {
        "data": {
            "items": [
                {"open_id": "ou_x", "union_id": "on_x", "mobile_visible": True},
            ],
            "has_more": False,
        }
    }
    with patch("app.feishu.real.httpx.get") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        users = p.list_users()
    assert len(users) == 1
    u = users[0]
    # user_id 缺失时回退 open_id，保证 feishu_user_id 非空（User.feishu_user_id not null）
    assert u.feishu_user_id == "ou_x"
    assert u.feishu_open_id == "ou_x"
    assert u.name == ""  # name 缺失用空串
    assert u.feishu_dept_id is None  # department_ids 缺失
    assert u.active is True  # status 缺失默认 active


def test_list_users_breaks_on_unchanged_page_token():
    """飞书异常返回 has_more=True 但 page_token 不变时，list_users 不得死循环，
    且不得丢弃当前页（可能含唯一数据）。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    # 两页 has_more=True 且 page_token 相同（"stuck"），但 items 不同——证明 page2 唯一数据被收集。
    pages = [
        {"data": {"items": [{"open_id": "ou_a"}], "has_more": True, "page_token": "stuck"}},
        {"data": {"items": [{"open_id": "ou_b"}], "has_more": True, "page_token": "stuck"}},
    ]
    calls = {"n": 0}

    class _Resp:
        def raise_for_status(self):
            return None
        def json(self):
            calls["n"] += 1
            if calls["n"] > 3:
                raise AssertionError("list_users did not terminate (infinite loop)")
            return pages[calls["n"] - 1]

    with patch("app.feishu.real.httpx.get", return_value=_Resp()):
        users = p.list_users()
    # page1 (ou_a) + page2 (ou_b) 都被收集；page_token==prev 后终止，无第三次请求越界
    assert [u.feishu_open_id for u in users] == ["ou_a", "ou_b"]
    assert calls["n"] == 2


def test_list_departments_breaks_on_unchanged_page_token():
    """飞书异常返回 has_more=True 但 page_token 不变时，list_departments 不得死循环，
    且不得丢弃当前页（可能含唯一数据）。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    # 两页 has_more=True 且 page_token 相同（"stuck"），但 items 不同——证明 page2 唯一数据被收集。
    pages = [
        {"data": {"items": [{"department_id": "od_a"}], "has_more": True, "page_token": "stuck"}},
        {"data": {"items": [{"department_id": "od_b"}], "has_more": True, "page_token": "stuck"}},
    ]
    calls = {"n": 0}

    class _Resp:
        def raise_for_status(self):
            return None
        def json(self):
            calls["n"] += 1
            if calls["n"] > 3:
                raise AssertionError("list_departments did not terminate (infinite loop)")
            return pages[calls["n"] - 1]

    with patch("app.feishu.real.httpx.get", return_value=_Resp()):
        depts = p.list_departments()
    # page1 (od_a) + page2 (od_b) 都被收集；page_token==prev 后终止，无第三次请求越界
    assert [d.feishu_dept_id for d in depts] == ["od_a", "od_b"]
    assert calls["n"] == 2


def test_tenant_token_cached_within_expiry_and_refreshes_after():
    """lru_cache 使 provider 跨请求复用；_tenant_token 必须按 expire 失效，否则 ~2h 后同步 401。"""
    p = RealProvider(_settings())
    calls = {"n": 0}

    def fake_post(url, **kw):
        calls["n"] += 1
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"tenant_access_token": f"tok{calls['n']}", "expire": 100}
        return resp

    with patch("app.feishu.real.httpx.post", side_effect=fake_post), \
         patch("app.feishu.real.time.time", return_value=1000.0):
        assert p._tenant_access_token() == "tok1"
        # 未过期：复用缓存，不重新请求
        assert p._tenant_access_token() == "tok1"
        assert calls["n"] == 1
    # 越过过期点（expire=100，余量 60，有效至 t=1040）
    with patch("app.feishu.real.httpx.post", side_effect=fake_post), \
         patch("app.feishu.real.time.time", return_value=2000.0):
        assert p._tenant_access_token() == "tok2"
        assert calls["n"] == 2


def test_real_exchange_oauth_handles_missing_user_id():
    """authen/v1/access_token 在部分应用类型下可能仅返回 open_id/union_id 而无 user_id——
    exchange_oauth 不得 KeyError，应回退 open_id 作为 feishu_user_id。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass tenant-token POST
    fake = {"data": {"open_id": "ou_y", "union_id": "on_y", "name": "张三"}}
    with patch("app.feishu.real.httpx.post") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        info = p.exchange_oauth("any-code")
    assert info.feishu_user_id == "ou_y"  # user_id 缺失回退 open_id
    assert info.feishu_open_id == "ou_y"
    assert info.name == "张三"


def test_real_exchange_oauth_raises_readable_error_on_used_code():
    """联调实测：OAuth code 一次性，重复消费时 authen 返回顶层错误响应
    {code:20003,msg:'code has been used'}（无 data）。exchange_oauth 不得
    KeyError('data') 黑盒，应抛含响应体的可读错误，便于前端/日志诊断。"""
    import pytest
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    fake = {"code": 20003, "msg": "code has been used"}  # 顶层无 data
    with patch("app.feishu.real.httpx.post") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        with pytest.raises(RuntimeError, match="code has been used"):
            p.exchange_oauth("stale-code")


def test_real_reply_message_uses_reply_api_endpoint():
    """联调实测：bot 主动 send_message 给用户 p2p 触发 230101（飞书限制）。
    正确路径是用 message_id 回复：POST /im/v1/messages/{message_id}/reply。
    reply_message 必须打 reply 端点（而非 send_message 的 /im/v1/messages），
    body 为 {msg_type, content}（无 receive_id）。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    fake = {"code": 0, "msg": "success", "data": {"message_id": "om_new"}}
    with patch("app.feishu.real.httpx.post") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        p.reply_message("om_orig123", {"header": {}})
    # 断言：打的是 reply 端点
    call = g.call_args
    url = call.args[0]
    assert "/im/v1/messages/om_orig123/reply" in url
    # 断言：body 无 receive_id，有 msg_type=interactive + content JSON 字符串
    body = call.kwargs["json"]
    assert "receive_id" not in body
    assert body["msg_type"] == "interactive"
    assert isinstance(body["content"], str)  # 卡片 JSON 字符串化


def test_real_reply_message_survives_non_json_error_body():
    """reviewer 指出：reply_message 日志里 r.json() 在非 JSON 错误响应体上会崩。
    飞书网关偶发返回 HTML/纯文本错误页时不得抛异常吃掉整个 webhook。"""
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    with patch("app.feishu.real.httpx.post") as g:
        g.return_value.json.side_effect = ValueError("not json")
        g.return_value.text = "<html>502 Bad Gateway</html>"
        g.return_value.status_code = 502
        g.return_value.raise_for_status.return_value = None
        # 不得抛异常
        p.reply_message("om_x", {"header": {}})


def test_real_reply_message_logs_failure_on_nonzero_code(caplog):
    """reviewer 指出：reply 失败（code!=0，如 230101 复发/过期 message_id）静默吞掉，
    webhook 恒返回 ok。应在 ERROR 级别记录失败，便于发现。"""
    import logging
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"
    p._token_expire = float("inf")  # bypass auth POST; new cache logic gates on expire
    with patch("app.feishu.real.httpx.post") as g:
        g.return_value.json.return_value = {"code": 230101, "msg": "Sending messages to users is temporarily unavailable."}
        g.return_value.text = '{"code":230101}'
        g.return_value.status_code = 200
        g.return_value.raise_for_status.return_value = None
        with caplog.at_level(logging.ERROR, logger="bot.webhook"):
            p.reply_message("om_fail", {"header": {}})
    assert any("230101" in rec.getMessage() for rec in caplog.records)



def test_handle_message_looks_up_user_by_open_id(db_session):
    from app.feishu.mock import MockProvider
    from app.models import Department, Document, User
    from app.services.bot_service import handle_message
    from app.services.sync_service import sync_contacts

    sync_contacts(db_session, MockProvider())
    db_session.commit()
    # u1 的 open_id 由 mock 提供（见 Step 3 修改）
    u1 = db_session.query(User).filter_by(feishu_user_id="u1").first()
    assert u1.feishu_open_id == "ou_u1"
    # 给 u1 所在部门注入一篇文档
    d1 = db_session.query(Department).filter_by(feishu_dept_id="d1").first()
    db_session.add(Document(feishu_doc_token="z", feishu_doc_type="docx",
                            title="请假流程", content_text="x", feishu_url="u",
                            owner_dept_id=d1.id, visible_dept_ids=[d1.id], sync_status="ok"))
    db_session.commit()
    # 用 open_id 触发机器人，应能命中（说明按 open_id 查到了 u1 及其部门）
    card = handle_message(db_session, MockProvider(), "ou_u1", "请假")
    assert "请假流程" in str(card)
    # 回退：传 user_id 仍能工作（向后兼容 smoke）
    card2 = handle_message(db_session, MockProvider(), "u1", "请假")
    assert "请假流程" in str(card2)


def _encrypt(key: str, plain: dict) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives import padding as sympad
    bk = hashlib.sha256(key.encode()).digest()
    iv = b"0123456789abcdef"
    pad = sympad.PKCS7(128).padder()
    data = pad.update(json.dumps(plain).encode()) + pad.finalize()
    enc = Cipher(algorithms.AES(bk), modes.CBC(iv)).encryptor()
    ct = enc.update(data) + enc.finalize()
    return json.dumps({"encrypt": base64.b64encode(iv + ct).decode()}).encode()


def test_webhook_url_verification_handshake(client):
    r = client.post("/api/bot/webhook", json={"type": "url_verification", "challenge": "abc123"})
    assert r.status_code == 200
    assert r.json() == {"challenge": "abc123"}


def test_webhook_decrypts_encrypted_event():
    # RealProvider 需要 settings.feishu_encrypt_key 才会解密；client 默认 MockProvider。
    # 直接对 RealProvider 单测解密路径：配置了 encrypt_key 后必须携带有效签名，否则被拒。
    import hashlib
    from app.feishu.real import RealProvider
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="mykey", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = _encrypt("mykey", {"type": "url_verification", "challenge": "dec_ok"})
    ts, nonce = "1700000000", "n1"
    sig = hashlib.sha256(f"{ts}{nonce}mykey".encode() + body).hexdigest()
    headers = {"X-Lark-Signature": sig, "X-Lark-Request-Timestamp": ts, "X-Lark-Request-Nonce": nonce}
    out = p.verify_webhook(headers, body)
    assert out["type"] == "url_verification"
    assert out["challenge"] == "dec_ok"


def test_epoch_to_iso_emits_no_deprecation_warning():
    """utcfromtimestamp 自 3.12 deprecated——_epoch_to_iso 不得触发 DeprecationWarning。"""
    import warnings
    from app.feishu.real import _epoch_to_iso
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert _epoch_to_iso("1717200000") == datetime.fromtimestamp(
            1717200000, tz=timezone.utc).replace(tzinfo=None).isoformat()


def test_webhook_signature_verified_when_configured():
    """配置 encrypt_key 后，携带正确 X-Lark-Signature 的请求应通过校验。"""
    import hashlib
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="sek", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"ok"}'
    ts, nonce = "1700000000", "n1"
    sig = hashlib.sha256(f"{ts}{nonce}sek".encode() + body).hexdigest()
    headers = {"X-Lark-Signature": sig, "X-Lark-Request-Timestamp": ts,
               "X-Lark-Request-Nonce": nonce}
    out = p.verify_webhook(headers, body)
    assert out["challenge"] == "ok"


def test_webhook_signature_rejects_tampered():
    """配置 encrypt_key 后，错误签名应抛 PermissionError，不得放行。"""
    import pytest
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="sek", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"x"}'
    headers = {"X-Lark-Signature": "deadbeef", "X-Lark-Request-Timestamp": "1",
               "X-Lark-Request-Nonce": "n"}
    with pytest.raises(PermissionError):
        p.verify_webhook(headers, body)


def test_webhook_rejects_mismatched_verification_token():
    """配置 verification_token 后，载荷 token 不匹配应抛 PermissionError。"""
    import pytest
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_verification_token="real-tok", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"x","token":"wrong"}'
    with pytest.raises(PermissionError):
        p.verify_webhook({}, body)


def test_webhook_accepts_matched_verification_token():
    """载荷 token 与配置一致时放行。"""
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_verification_token="real-tok", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"ok","token":"real-tok"}'
    out = p.verify_webhook({}, body)
    assert out["challenge"] == "ok"


def test_webhook_rejects_absent_signature_when_configured():
    """配置了 encrypt_key 后，伪造者省略 X-Lark-Signature 不得绕过校验——缺失即拒。"""
    import pytest
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="sek", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"x"}'
    with pytest.raises(PermissionError):
        p.verify_webhook({}, body)  # 无任何签名头


def test_webhook_rejects_absent_token_when_configured():
    """配置了 verification_token 后，载荷省略 token 字段不得绕过校验——缺失即拒。"""
    import pytest
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_verification_token="real-tok", jwt_secret="strong-secret")
    p = RealProvider(s)
    body = b'{"type":"url_verification","challenge":"x"}'  # 无 token 字段
    with pytest.raises(PermissionError):
        p.verify_webhook({}, body)


def test_decrypt_rejects_invalid_padding():
    """篡改密文导致 PKCS7 填充非法时，_decrypt 应抛 ValueError 而非返回乱码。"""
    import pytest
    s = Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                 feishu_encrypt_key="mykey", jwt_secret="strong-secret")
    p = RealProvider(s)
    # 16 字节固定 iv + 16 字节全 0xff（非合法 PKCS7 填充），base64 编码。
    bad = base64.b64encode(b"0123456789abcdef" + b"\xff" * 16).decode()
    with pytest.raises(ValueError):
        p._decrypt(bad)
