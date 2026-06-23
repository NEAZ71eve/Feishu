import json
import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider
from app.feishu.base import FeishuProvider
from app.services.bot_service import handle_message

router = APIRouter(prefix="/bot", tags=["bot"])
log = logging.getLogger("bot.webhook")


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
    try:
        text = json.loads(content).get("text", "")
    except Exception:
        text = ""
    user_id = event.get("event", {}).get("sender", {}).get("sender_id", {}).get("open_id", "")
    message_id = msg.get("message_id", "")
    if text and user_id and message_id:
        handle_message(db, provider, user_id, text, message_id=message_id)
        log.info("handled message_id=%s open_id=%s text=%r", message_id, user_id, text)
    return {"ok": True}
