from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class UserInfo:
    feishu_user_id: str
    name: str
    dept_id: str | None  # feishu dept id
    feishu_open_id: str | None = None


@dataclass
class DeptInfo:
    feishu_dept_id: str
    name: str
    parent_feishu_id: str | None


@dataclass
class UserContact:
    feishu_user_id: str
    name: str
    feishu_dept_id: str | None
    active: bool
    feishu_open_id: str | None = None


@dataclass
class DocMeta:
    token: str
    doc_type: str  # docx / wiki / sheet
    title: str
    url: str
    author_feishu_id: str | None
    updated_at: str | None  # ISO 字符串


class FeishuProvider(Protocol):
    def exchange_oauth(self, code: str) -> UserInfo: ...
    def list_departments(self) -> list[DeptInfo]: ...
    def list_users(self) -> list[UserContact]: ...
    def list_folder_docs(self, folder_token: str) -> list[DocMeta]: ...
    def get_doc_content(self, doc_token: str, doc_type: str) -> str: ...
    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None: ...
    def reply_message(self, message_id: str, card: dict[str, Any]) -> None: ...
    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]: ...
