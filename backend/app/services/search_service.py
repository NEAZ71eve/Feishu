from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Document
from app.services.perm_service import can_view


def search(db: Session, query: str, user_dept_id: int | None) -> list[Document]:
    q = query.strip()
    if not q:
        return []
    rows = db.query(Document).filter(
        Document.sync_status == "ok",
        or_(
            Document.title.ilike(f"%{q}%"),
            Document.content_text.ilike(f"%{q}%"),
        ),
    ).all()
    return [r for r in rows if can_view(r, user_dept_id)]


def snippet(text: str, query: str, width: int = 80) -> str:
    idx = text.lower().find(query.lower())
    if idx < 0:
        return text[:width]
    start = max(0, idx - width // 2)
    return ("…" if start > 0 else "") + text[start:start + width] + "…"
