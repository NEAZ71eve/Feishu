from app.config import Settings
from app.feishu import get_provider
from app.feishu.mock import MockProvider


def test_factory_returns_mock_by_default():
    p = get_provider(Settings(feishu_mode="mock"))
    assert isinstance(p, MockProvider)


def test_mock_exchange_oauth():
    p = MockProvider()
    info = p.exchange_oauth("any-code")
    assert info.feishu_user_id == "u1"
    assert info.name == "张三"


def test_mock_list_departments():
    p = MockProvider()
    depts = p.list_departments()
    assert len(depts) == 2
    assert depts[0].name == "工程部"


def test_mock_list_folder_docs():
    p = MockProvider()
    docs = p.list_folder_docs("root")
    assert len(docs) == 3
    assert docs[0].title


def test_mock_get_doc_content():
    p = MockProvider()
    docs = p.list_folder_docs("root")
    text = p.get_doc_content(docs[0].token, docs[0].doc_type)
    assert "正文" in text


def test_mock_verify_webhook_returns_event():
    p = MockProvider()
    ev = p.verify_webhook({}, b'{"event_type":"doc_updated","doc_token":"t1"}')
    assert ev["event_type"] == "doc_updated"


def test_factory_caches_provider_instance_for_same_app():
    # 同 (mode, app_id) 应返回同一 provider 实例，使 RealProvider._tenant_token 跨请求复用。
    p1 = get_provider(Settings(feishu_mode="mock", feishu_app_id="appX"))
    p2 = get_provider(Settings(feishu_mode="mock", feishu_app_id="appX"))
    assert p1 is p2


def test_factory_returns_distinct_instance_for_distinct_app():
    p1 = get_provider(Settings(feishu_mode="mock", feishu_app_id="appX"))
    p2 = get_provider(Settings(feishu_mode="mock", feishu_app_id="appY"))
    assert p1 is not p2


def test_factory_caches_real_provider_instance():
    # real 模式同样按 (mode, app_id) 缓存——RealProvider 构造不发网络请求（token 懒加载）。
    from app.feishu.real import RealProvider
    s = Settings(feishu_mode="real", feishu_app_id="appR",
                 feishu_app_secret="x", jwt_secret="s")
    p1 = get_provider(s)
    p2 = get_provider(s)
    assert isinstance(p1, RealProvider)
    assert p1 is p2
