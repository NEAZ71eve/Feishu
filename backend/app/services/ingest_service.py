from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.feishu.base import DocMeta, FeishuProvider
from app.models import Document, User


def ingest_doc(
    db: Session,
    provider: FeishuProvider,
    doc_token: str,
    doc_type: str,
    meta: DocMeta | None = None,
) -> Document:
    if meta is None:
        # 从 provider 重新取（real 场景）
        metas = [m for m in provider.list_folder_docs("") if m.token == doc_token]
        meta = metas[0] if metas else DocMeta(doc_token, doc_type, "", "", None, None)

    doc = db.query(Document).filter_by(feishu_doc_token=doc_token).first()
    is_new = doc is None
    if doc is None:
        doc = Document(
            feishu_doc_token=doc_token, feishu_doc_type=doc_type,
            title=meta.title, feishu_url=meta.url,
            visible_dept_ids=[], sync_status="pending",
        )
        db.add(doc)
    else:
        # 增量：updated_at 未变则跳过重抽取
        if doc.feishu_updated_at and meta.updated_at and doc.feishu_updated_at.isoformat() == meta.updated_at:
            return doc

    # 作者
    if meta.author_feishu_id:
        au = db.query(User).filter_by(feishu_user_id=meta.author_feishu_id).first()
        if au:
            doc.author_user_id = au.id
            doc.owner_dept_id = au.dept_id

    try:
        doc.content_text = provider.get_doc_content(doc_token, doc_type)
        doc.sync_status = "ok"
    except Exception:
        doc.sync_status = "failed"

    doc.title = meta.title or doc.title
    doc.feishu_url = meta.url or doc.feishu_url
    doc.feishu_updated_at = datetime.fromisoformat(meta.updated_at) if meta.updated_at else None
    doc.synced_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return doc
