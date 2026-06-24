from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    feishu_mode: str = "mock"
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_verification_token: str = ""
    feishu_encrypt_key: str = ""
    feishu_redirect_uri: str = "http://localhost:5173/auth/callback"

    database_url: str = "postgresql+psycopg://kb:kb@localhost:5432/kb"
    jwt_secret: str = "dev-secret-change-me"

    super_admin_feishu_user_ids: str = ""

    cors_origins: str = "http://localhost:5173"

    @property
    def super_admin_ids(self) -> list[str]:
        return [x for x in self.super_admin_feishu_user_ids.split(",") if x]

    @property
    def cors_origin_list(self) -> list[str]:
        # 逗号分隔的允许跨域 origin 列表，去空白与空串。
        # 默认仅前端 dev 地址；生产用 CORS_ORIGINS=https://kb.example.com 配置。
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]


def get_settings() -> Settings:
    return Settings()
