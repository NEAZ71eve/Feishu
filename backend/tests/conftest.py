import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer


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
