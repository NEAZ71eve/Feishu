import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="session")
def pg_url():
    with PostgresContainer("stvecs/pg-zhparser:16", driver="psycopg") as pg:
        url = pg.get_connection_url()
        # 安装 zhparser 扩展
        eng = create_engine(url)
        with eng.connect() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS zhparser"))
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
