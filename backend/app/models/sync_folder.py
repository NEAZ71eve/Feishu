from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SyncFolder(Base):
    __tablename__ = "sync_folders"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_folder_token: Mapped[str] = mapped_column(String(128), unique=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
