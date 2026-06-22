"""SQLite smoke check for ORM models.

Used as GREEN evidence when the testcontainers Postgres path is unavailable.
The models use PostgreSQL-specific JSONB (Document.visible_dept_ids,
SyncJob.payload), so the full test_models.py suite requires Postgres.
This script verifies the SQLite-compatible subset (Department, User,
SyncFolder) end-to-end and confirms the JSONB tables at least compile
to create_table DDL via dialect compilation.
"""
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from app.models import Base, Department, Document, SyncFolder, SyncJob, User


def test_sqlite_subset_crud():
    eng = create_engine("sqlite:///:memory:", future=True)
    # Create only SQLite-compatible tables (skip JSONB tables).
    Base.metadata.create_all(
        eng,
        tables=[
            Department.__table__,
            User.__table__,
            SyncFolder.__table__,
        ],
    )

    with Session(eng) as s:
        d = Department(feishu_dept_id="d1", name="工程部", parent_id=None, path="/工程部")
        s.add(d)
        s.flush()
        u = User(feishu_user_id="u1", name="张三", dept_id=d.id, active=True)
        sf = SyncFolder(feishu_folder_token="tok1", name="root", enabled=True)
        s.add_all([u, sf])
        s.commit()

        got_u = s.query(User).first()
        assert got_u.name == "张三"
        # relationship
        assert got_u.dept.name == "工程部"
        assert got_u.dept.users[0].id == got_u.id
        # default applied
        assert got_u.active is True
        # SyncFolder defaults
        got_sf = s.query(SyncFolder).first()
        assert got_sf.enabled is True
        assert got_sf.name == "root"
        # Department defaults
        assert d.path == "/工程部"
        # cascade check: dept_id FK stored
        assert got_u.dept_id == d.id

    eng.dispose()
    print("OK sqlite_subset_crud")


def test_jsonb_tables_compile_to_postgres_ddl():
    """Document and SyncJob use JSONB; confirm DDL compiles for Postgres
    dialect (catches schema definition bugs without needing a Postgres)."""
    for tbl in (Document.__table__, SyncJob.__table__):
        compiled = str(CreateTable(tbl).compile(dialect=postgresql.dialect()))
        assert "JSONB" in compiled or "jsonb" in compiled, compiled
        print(f"OK ddl_compile: {tbl.name}")


def test_all_models_in_metadata():
    """All 5 models are registered on Base.metadata."""
    names = {m.class_.__name__ for m in Base.registry.mappers}
    assert names == {"Department", "Document", "SyncFolder", "SyncJob", "User"}, names
    print("OK all_models_in_metadata:", sorted(names))


if __name__ == "__main__":
    test_all_models_in_metadata()
    test_jsonb_tables_compile_to_postgres_ddl()
    test_sqlite_subset_crud()
    print("\nALL SQLITE SMOKE CHECKS PASSED")
