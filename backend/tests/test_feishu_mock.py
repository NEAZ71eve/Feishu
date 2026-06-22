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
