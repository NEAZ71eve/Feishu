from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_doc_token: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    feishu_doc_type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(512))
    author_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, default="")
    feishu_url: Mapped[str] = mapped_column(String(1024), default="")
    owner_dept_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    visible_dept_ids: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    feishu_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    sync_status: Mapped[str] = mapped_column(String(16), default="pending")
