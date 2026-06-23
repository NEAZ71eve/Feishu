from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, bot, search


def create_app() -> FastAPI:
    app = FastAPI(title="飞书知识库 MVP")
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"],
        allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
    )
    app.include_router(auth.router)
    app.include_router(search.router)
    app.include_router(admin.router)
    app.include_router(bot.router)

    @app.get("/health")
    def health():
        return {"ok": True}

    from app.db import engine
    from app.models.base import Base
    from app.scheduler import shutdown_scheduler, start_scheduler

    @app.on_event("startup")
    def _startup():
        # MVP: auto-create schema on boot (no Alembic migrations yet).
        Base.metadata.create_all(bind=engine)
        start_scheduler(app)

    @app.on_event("shutdown")
    def _shutdown():
        shutdown_scheduler()

    return app


app = create_app()
