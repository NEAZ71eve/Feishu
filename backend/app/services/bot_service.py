from sqlalchemy.orm import Session

from app.feishu.base import FeishuProvider
from app.models import Document, User
from app.services.search_service import search, snippet


def build_card(query: str, hits: list[Document]) -> dict:
    if not hits:
        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": f"没有找到关于「{query}」的知识"},
                "template": "orange",
            },
            "elements": [{"tag": "div", "text": {"tag": "lark_md",
                "content": "试试换个关键词，或联系管理员补充知识。"}}],
        }
    elements = []
    for h in hits[:5]:
        elements.append({
            "tag": "div",
            "text": {"tag": "lark_md",
                     "content": f"**[{h.title}]({h.feishu_url})**\n{snippet(h.content_text, query)}"},
        })
    elements.append({"tag": "hr"})
    elements.append({"tag": "note",
                     "elements": [{"tag": "plain_text", "content": f"共 {len(hits)} 条结果，仅展示前 5 条"}]})
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": f"找到 {len(hits)} 条结果，关于「{query}」"},
            "template": "green",
        },
        "elements": elements,
    }


def handle_message(
    db: Session, provider: FeishuProvider, recipient_id: str, text: str,
    message_id: str | None = None,
) -> dict:
    # webhook 收到的 recipient_id 是 open_id；先按 open_id 查用户做部门过滤，
    # 查不到再回退 user_id（兼容 mock smoke 测试与历史调用）。
    user = db.query(User).filter_by(feishu_open_id=recipient_id).first()
    if user is None:
        user = db.query(User).filter_by(feishu_user_id=recipient_id).first()
    dept_id = user.dept_id if user else None
    hits = search(db, text, dept_id)
    card = build_card(text, hits)
    # 联调实测：bot 主动 send_message 给用户 p2p 触发 230101（飞书限制）。
    # 有 message_id 时走 reply 路径（回复用户消息，不受 230101 限制）；
    # 无 message_id 时回退 send_message（兼容 mock 测试与无 webhook 上下文的调用）。
    if message_id:
        provider.reply_message(message_id, card)
    else:
        provider.send_message(recipient_id, card)
    return card
