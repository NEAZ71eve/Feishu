from pydantic import BaseModel


class BotEvent(BaseModel):
    feishu_user_id: str
    text: str
