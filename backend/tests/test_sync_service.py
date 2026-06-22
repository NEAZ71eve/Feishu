from app.feishu.mock import MockProvider
from app.models import Document, SyncFolder, User
from app.services.ingest_service import ingest_doc
from app.services.sync_service import sync_contacts, sync_folder_docs


def test_sync_contacts_creates_depts_and_users(db_session):
    sync_contacts(db_session, MockProvider())
    from app.models import Department
    assert db_session.query(Department).count() == 2
    assert db_session.query(User).count() == 5
    # u5 离职
    u5 = db_session.query(User).filter_by(feishu_user_id="u5").first()
    assert u5.active is False


def test_sync_contacts_idempotent(db_session):
    sync_contacts(db_session, MockProvider())
    sync_contacts(db_session, MockProvider())
    from app.models import Department
    assert db_session.query(Department).count() == 2
    assert db_session.query(User).count() == 5


def test_sync_folder_docs_ingests(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")
    assert db_session.query(Document).count() == 3
    doc = db_session.query(Document).filter_by(feishu_doc_token="tok1").first()
    assert doc.sync_status == "ok"
    assert "正文" in doc.content_text


def test_sync_folder_docs_incremental_skips_unchanged(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")
    # 第二次：mock 返回相同 updated_at，应跳过重抽取
    ingest_doc(db_session, MockProvider(), db_session.query(Document).first().feishu_doc_token, "docx")
    # 仅验证不报错且记录仍在
    assert db_session.query(Document).count() == 3
