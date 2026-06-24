from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, bot, search


def create_app() -> FastAPI:
    app = FastAPI(title="飞书知识库 MVP")
    from app.config import get_settings
    cors = get_settings().cors_origin_list
    app.add_middleware(
        CORSMiddleware, allow_origins=cors,
        allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
    )
    app.include_router(auth.router, prefix="/api")
    app.include_router(search.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(bot.router, prefix="/api")

    @app.get("/health")
    def health():
        return {"ok": True}

    from app.config import get_settings
    from app.db import SessionLocal, engine
    from app.models import SyncFolder
    from app.models.base import Base
    from app.scheduler import shutdown_scheduler, start_scheduler

    @app.on_event("startup")
    def _startup():
        settings = get_settings()
        # 拒绝在 real 模式下沿用默认 JWT 密钥（防止 token 伪造）。
        if settings.feishu_mode == "real" and settings.jwt_secret == "dev-secret-change-me":
            raise RuntimeError("real 模式必须设置 JWT_SECRET，禁止沿用默认值")
        # MVP: auto-create schema on boot (no Alembic migrations yet).
        Base.metadata.create_all(bind=engine)
        # mock 模式下默认绑定一个入库文件夹，确保启动即有可检索文档。
        if settings.feishu_mode == "mock":
            with SessionLocal() as db:
                if not db.query(SyncFolder).first():
                    db.add(SyncFolder(feishu_folder_token="root", name="root"))
                    db.commit()
        start_scheduler(app)

    @app.on_event("shutdown")
    def _shutdown():
        shutdown_scheduler()

    return app


app = create_app()
