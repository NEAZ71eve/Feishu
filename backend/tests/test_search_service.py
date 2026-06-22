from app.feishu.mock import MockProvider
from app.models import Department, Document, User
from app.services.search_service import search
from app.services.sync_service import sync_contacts


def _seed(db_session):
    sync_contacts(db_session, MockProvider())
    d1 = db_session.query(Department).filter_by(feishu_dept_id="d1").first()
    d2 = db_session.query(Department).filter_by(feishu_dept_id="d2").first()
    # 文档 A：全员可见
    db_session.add(Document(
        feishu_doc_token="a", feishu_doc_type="docx", title="请假流程",
        content_text="员工请假流程说明", feishu_url="u",
        owner_dept_id=d1.id, visible_dept_ids=[], sync_status="ok",
    ))
    # 文档 B：仅工程部(d1)可见
    db_session.add(Document(
        feishu_doc_token="b", feishu_doc_type="docx", title="工程规范",
        content_text="工程部内部规范", feishu_url="u",
        owner_dept_id=d1.id, visible_dept_ids=[d1.id], sync_status="ok",
    ))
    db_session.commit()
    return d1.id, d2.id


def test_search_keyword_matches(db_session):
    d1, d2 = _seed(db_session)
    results = search(db_session, "请假", user_dept_id=d1)
    assert len(results) == 1
    assert results[0].feishu_doc_token == "a"


def test_search_respects_visible_dept(db_session):
    d1, d2 = _seed(db_session)
    # 产品部(d2)用户搜"规范"：B 对 d2 不可见，应为 0
    results = search(db_session, "规范", user_dept_id=d2)
    assert len(results) == 0
    # 工程部(d1)用户搜"规范"：B 可见
    results = search(db_session, "规范", user_dept_id=d1)
    assert len(results) == 1


def test_search_empty_query_returns_nothing(db_session):
    _seed(db_session)
    assert search(db_session, "", user_dept_id=None) == []
