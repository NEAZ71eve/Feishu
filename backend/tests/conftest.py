import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

from app.feishu.mock import MockProvider
from app.main import create_app
from app.services.sync_service import sync_contacts


@pytest.fixture(scope="session")
def pg_url():
    # Plain postgres suffices for MVP models (search uses ILIKE, not tsvector).
    # stvecs/pg-zhparser:16 is unpullable in this env (docker.io blocked),
    # but a locally-cached postgres:15-alpine image is available and works
    # with testcontainers. pg_trgm is available on plain postgres; zhparser
    # is not and is unused by MVP models.
    with PostgresContainer("postgres:15-alpine", driver="psycopg") as pg:
        url = pg.get_connection_url()
        eng = create_engine(url)
        with eng.connect() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            c.commit()
        eng.dispose()
        yield url


@pytest.fixture
def db_session(pg_url):
    # Deferred import: app.models.base is created in Task 3.
    # Keeping this inside the fixture lets conftest load cleanly now
    # and the fixture becomes usable once Task 3 lands.
    from app.models.base import Base

    eng = create_engine(pg_url)
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)
    s = Session()
    yield s
    s.close()
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def client(db_session, monkeypatch):
    from app.api import deps

    # FastAPI's `Depends(fn)` captures the function reference at route
    # registration time (inside create_app() below). Monkeypatching the module
    # attribute afterwards does NOT propagate to the already-registered routes.
    # So for the FastAPI layer we use `app.dependency_overrides` keyed by the
    # ORIGINAL function references (captured here before any monkeypatch).
    orig_get_db = deps.get_db
    orig_get_provider = deps.get_provider

    app = create_app()

    def _test_db():
        yield db_session

    app.dependency_overrides[orig_get_db] = _test_db
    app.dependency_overrides[orig_get_provider] = lambda: MockProvider()

    # Also rebind module attrs so direct calls inside tests (e.g.
    # `next(dmod.get_db())` in test_search_returns_hits) resolve to the test db.
    monkeypatch.setattr(deps, "get_db", _test_db)
    monkeypatch.setattr(deps, "get_provider", lambda: MockProvider())

    # sync_contacts seeds departments d1/d2 and users u1..u5. Note: the brief
    # also re-adds Department(d1) here, but sync_contacts already created d1
    # (MockProvider.list_departments returns d1) and feishu_dept_id is unique,
    # so that re-add would raise IntegrityError. Omitted as a minimal fix.
    sync_contacts(db_session, MockProvider())
    db_session.commit()
    return TestClient(app)
