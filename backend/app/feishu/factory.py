from app.config import Settings
from app.feishu.base import FeishuProvider
from app.feishu.mock import MockProvider


def get_provider(settings: Settings) -> FeishuProvider:
    if settings.feishu_mode == "real":
        from app.feishu.real import RealProvider
        return RealProvider(settings)
    return MockProvider()
