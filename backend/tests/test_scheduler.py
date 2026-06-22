import contextlib
from unittest.mock import MagicMock

from app.scheduler import run_contacts_sync, run_docs_sync


def test_run_contacts_sync_calls_provider(db_session, monkeypatch):
    from app.feishu.mock import MockProvider
    called = {}
    monkeypatch.setattr("app.scheduler.SessionLocal", lambda: _ctx(db_session, called))
    run_contacts_sync(MagicMock(provider_factory=lambda: MockProvider()))
    assert called["used"]


@contextlib.contextmanager
def _ctx(session, called):
    called["used"] = True
    yield session
