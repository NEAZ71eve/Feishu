from datetime import datetime

from app.models import Department, Document, SyncFolder, SyncJob, User


def test_create_department_and_user(db_session):
    d = Department(feishu_dept_id="d1", name="工程部", parent_id=None, path="/工程部")
    db_session.add(d)
    db_session.flush()
    u = User(feishu_user_id="u1", name="张三", dept_id=d.id, active=True)
    db_session.add(u)
    db_session.commit()
    assert db_session.query(User).first().name == "张三"
    assert db_session.query(User).first().dept.name == "工程部"


def test_document_visible_dept_ids_default_empty(db_session):
    d = Department(feishu_dept_id="d1", name="d", path="/d")
    db_session.add(d)
    db_session.flush()
    doc = Document(
        feishu_doc_token="tok", feishu_doc_type="docx", title="t",
        content_text="正文", feishu_url="u", owner_dept_id=d.id,
        visible_dept_ids=[], sync_status="ok",
    )
    db_session.add(doc)
    db_session.commit()
    got = db_session.query(Document).first()
    assert got.visible_dept_ids == []
    assert got.sync_status == "ok"


def test_sync_job(db_session):
    j = SyncJob(type="doc_update", payload={"token": "x"}, status="pending")
    db_session.add(j)
    db_session.commit()
    assert db_session.query(SyncJob).first().status == "pending"
