from app.feishu.mock import MockProvider
from app.services.bot_service import build_card, handle_message
from app.services.sync_service import sync_contacts, sync_folder_docs
from app.models import SyncFolder


def _seed(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")


def test_build_card_with_hits():
    from app.models import Document
    doc = Document(feishu_doc_token="t", feishu_doc_type="docx", title="请假流程",
                   content_text="内容", feishu_url="https://f/t",
                   visible_dept_ids=[], sync_status="ok")
    card = build_card("请假", [doc])
    assert card["header"]["title"]["content"].startswith("找到 1 条结果")
    assert any("请假流程" in str(e) for e in card["elements"])


def test_build_card_no_hits():
    card = build_card("不存在的词", [])
    assert "没有找到" in card["header"]["title"]["content"]


def test_handle_message_pushes_card(db_session):
    _seed(db_session)
    p = MockProvider()
    card = handle_message(db_session, p, "u1", "请假")
    assert hasattr(p, "last_sent")
    assert p.last_sent[0] == "u1"
    assert "请假流程" in str(p.last_sent[1])


def test_handle_message_with_message_id_replies(db_session):
    """有 message_id 时走 reply 路径（绕过 230101），不调 send_message。"""
    _seed(db_session)
    p = MockProvider()
    card = handle_message(db_session, p, "ou_u1", "请假", message_id="om_x")
    assert hasattr(p, "last_reply")
    assert p.last_reply[0] == "om_x"
    assert card == p.last_reply[1]  # handle_message 返回值即 reply_message 收到的卡片
    assert "请假流程" in str(card)
    # reply 路径不应触发 send_message
    assert not hasattr(p, "last_sent")


def test_handle_message_without_message_id_sends(db_session):
    """无 message_id 时回退 send_message（兼容 mock 测试与无 webhook 上下文调用）。"""
    _seed(db_session)
    p = MockProvider()
    handle_message(db_session, p, "ou_u1", "请假")
    assert hasattr(p, "last_sent")
    assert p.last_sent[0] == "ou_u1"
    assert not hasattr(p, "last_reply")
