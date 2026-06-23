from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.db import SessionLocal
from app.feishu import get_provider
from app.models import SyncFolder
from app.services.sync_service import sync_contacts, sync_folder_docs

_scheduler: BackgroundScheduler | None = None


def run_contacts_sync(_app=None) -> None:
    provider = get_provider(get_settings())
    with SessionLocal() as db:
        sync_contacts(db, provider)


def run_docs_sync(_app=None) -> None:
    provider = get_provider(get_settings())
    with SessionLocal() as db:
        for f in db.query(SyncFolder).filter_by(enabled=True).all():
            try:
                sync_folder_docs(db, provider, f.feishu_folder_token)
            except Exception:
                continue


def start_scheduler(app=None) -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler
    sched = BackgroundScheduler()
    sched.add_job(run_contacts_sync, IntervalTrigger(hours=1), id="contacts")
    sched.add_job(run_docs_sync, IntervalTrigger(minutes=30), id="docs")
    # 启动即触发一次全量
    sched.add_job(run_contacts_sync, "date", id="contacts-bootstrap")
    sched.add_job(run_docs_sync, "date", id="docs-bootstrap")
    sched.start()
    _scheduler = sched
    return sched


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        return
    _scheduler.shutdown(wait=False)
    _scheduler = None
