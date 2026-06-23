from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider
from app.feishu.base import FeishuProvider
from app.services.bot_service import handle_message

router = APIRouter(prefix="/bot", tags=["bot"])


@router.post("/webhook")
async def webhook(
    request: Request,
    db: Session = Depends(get_db),
    provider: FeishuProvider = Depends(get_provider),
):
    body = await request.body()
    event = provider.verify_webhook(dict(request.headers), body)
    if event.get("type") == "url_verification":
        return {"challenge": event.get("challenge", "")}
    # MVP：仅处理 IM 消息事件
    msg = event.get("event", {}).get("message", {})
    content = msg.get("content", "{}")
    import json
    try:
        text = json.loads(content).get("text", "")
    except Exception:
        text = ""
    user_id = event.get("event", {}).get("sender", {}).get("sender_id", {}).get("open_id", "")
    if text and user_id:
        handle_message(db, provider, user_id, text)
    return {"ok": True}
