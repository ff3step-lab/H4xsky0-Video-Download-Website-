"""TTL cleanup: every minute, drop expired DB rows and any temp file older than
RETENTION_SECONDS. Streamed media never touches disk, so this mostly guards the
optional merge/temp folder.
"""
import os
import time

from apscheduler.schedulers.background import BackgroundScheduler

from . import config, database

_scheduler: BackgroundScheduler | None = None


def purge_once() -> dict:
    now = time.time()
    rows_deleted = database.purge_expired(now)

    files_deleted = 0
    if os.path.isdir(config.TEMP_DIR):
        for name in os.listdir(config.TEMP_DIR):
            path = os.path.join(config.TEMP_DIR, name)
            try:
                if os.path.isfile(path) and now - os.path.getmtime(path) > config.RETENTION_SECONDS:
                    os.remove(path)
                    files_deleted += 1
            except OSError:
                pass

    return {"rows_deleted": rows_deleted, "files_deleted": files_deleted}


def start() -> None:
    global _scheduler
    os.makedirs(config.TEMP_DIR, exist_ok=True)
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(purge_once, "interval", seconds=60, id="media-purge", max_instances=1)
    _scheduler.start()


def shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)
        globals()["_scheduler"] = None
