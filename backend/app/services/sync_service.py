from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.feishu.base import FeishuProvider
from app.models import Department, Document, SyncFolder, User


def sync_contacts(db: Session, provider: FeishuProvider) -> None:
    # 部门
    dept_id_map: dict[str, int] = {}
    for d in provider.list_departments():
        row = db.query(Department).filter_by(feishu_dept_id=d.feishu_dept_id).first()
        if row is None:
            row = Department(feishu_dept_id=d.feishu_dept_id, name=d.name, path=f"/{d.name}")
            db.add(row)
            db.flush()
        else:
            row.name = d.name
        dept_id_map[d.feishu_dept_id] = row.id
    db.commit()

    # 用户
    for u in provider.list_users():
        row = db.query(User).filter_by(feishu_user_id=u.feishu_user_id).first()
        dept_db_id = dept_id_map.get(u.feishu_dept_id) if u.feishu_dept_id else None
        if row is None:
            row = User(
                feishu_user_id=u.feishu_user_id, name=u.name,
                dept_id=dept_db_id, active=u.active,
                feishu_open_id=u.feishu_open_id,
            )
            db.add(row)
        else:
            row.name = u.name
            row.dept_id = dept_db_id
            row.active = u.active
            row.feishu_open_id = u.feishu_open_id or row.feishu_open_id
        row.synced_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()


def sync_folder_docs(db: Session, provider: FeishuProvider, folder_token: str) -> None:
    from app.services.ingest_service import ingest_doc
    for meta in provider.list_folder_docs(folder_token):
        ingest_doc(db, provider, meta.token, meta.doc_type, meta)
