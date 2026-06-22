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

    @property
    def super_admin_ids(self) -> list[str]:
        return [x for x in self.super_admin_feishu_user_ids.split(",") if x]


def get_settings() -> Settings:
    return Settings()
