from typing import Any

from app.feishu.base import DeptInfo, DocMeta, UserContact, UserInfo


class MockProvider:
    def exchange_oauth(self, code: str) -> UserInfo:
        return UserInfo(feishu_user_id="u1", name="张三", dept_id="d1", feishu_open_id="ou_u1")

    def list_departments(self) -> list[DeptInfo]:
        return [
            DeptInfo(feishu_dept_id="d1", name="工程部", parent_feishu_id=None),
            DeptInfo(feishu_dept_id="d2", name="产品部", parent_feishu_id=None),
        ]

    def list_users(self) -> list[UserContact]:
        return [
            UserContact("u1", "张三", "d1", True, "ou_u1"),
            UserContact("u2", "李四", "d1", True, "ou_u2"),
            UserContact("u3", "王五", "d2", True, "ou_u3"),
            UserContact("u4", "赵六", "d2", True, "ou_u4"),
            UserContact("u5", "钱七", "d1", False, "ou_u5"),  # 离职
        ]

    def list_folder_docs(self, folder_token: str) -> list[DocMeta]:
        return [
            DocMeta("tok1", "docx", "请假流程说明", "https://feishu/doc/tok1", "u2", "2026-06-01T00:00:00"),
            DocMeta("tok2", "docx", "报销制度", "https://feishu/doc/tok2", "u3", "2026-06-02T00:00:00"),
            DocMeta("tok3", "sheet", "项目周报模板", "https://feishu/sheet/tok3", "u1", "2026-06-03T00:00:00"),
        ]

    def get_doc_content(self, doc_token: str, doc_type: str) -> str:
        return f"这是文档 {doc_token} 的正文内容。包含请假、报销等流程说明。"

    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None:
        # mock：记录最后发送的卡片供测试断言
        self.last_sent = (feishu_user_id, card)

    def reply_message(self, message_id: str, card: dict[str, Any]) -> None:
        # mock：记录最后回复的卡片供测试断言
        self.last_reply = (message_id, card)

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]:
        import json
        return json.loads(body)
