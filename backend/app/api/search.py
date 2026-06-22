from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models import User
from app.schemas.search import SearchHit, SearchResponse
from app.services.search_service import search, snippet

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResponse)
def do_search(
    q: str = Query(""),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    hits = search(db, q, user.dept_id)
    return SearchResponse(hits=[
        SearchHit(id=h.id, title=h.title, feishu_url=h.feishu_url,
                  snippet=snippet(h.content_text, q),
                  updated_at=h.feishu_updated_at)
        for h in hits
    ])
