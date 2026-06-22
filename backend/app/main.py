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

    from app.scheduler import start_scheduler

    @app.on_event("startup")
    def _startup():
        start_scheduler(app)

    return app


app = create_app()
