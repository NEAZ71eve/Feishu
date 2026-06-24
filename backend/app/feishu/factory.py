from functools import lru_cache

from app.config import Settings, get_settings
from app.feishu.base import FeishuProvider
from app.feishu.mock import MockProvider


@lru_cache(maxsize=8)
def _cached_provider(feishu_mode: str, feishu_app_id: str) -> FeishuProvider:
    # 按 (mode, app_id) 缓存 provider 实例，使 RealProvider._tenant_token 跨请求复用，
    # 避免每请求重建 provider 导致 tenant token 反复刷新。其余 settings 字段在进程
    # 生命周期内不变（.env 启动读取）；测试通过 dependency_overrides 绕过此处。
    settings = get_settings()
    if feishu_mode == "real":
        from app.feishu.real import RealProvider
        return RealProvider(settings)
    return MockProvider()


def get_provider(settings: Settings) -> FeishuProvider:
    return _cached_provider(settings.feishu_mode, settings.feishu_app_id)
