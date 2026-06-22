from datetime import datetime

from pydantic import BaseModel


class SearchHit(BaseModel):
    id: int
    title: str
    feishu_url: str
    snippet: str
    updated_at: datetime | None


class SearchResponse(BaseModel):
    hits: list[SearchHit]
