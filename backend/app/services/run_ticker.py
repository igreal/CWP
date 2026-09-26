"""Ticker en proceso: despierta runs con espera vencida mientras haya una réplica viva.

Con la Container App escalada a cero no hay réplica que tique; por eso el mismo
barrido está expuesto en POST /api/runs/tick para que un cron externo (Container
Apps Job, o simplemente mantener minReplicas=1) garantice el despertar en PRO.
El lease de agent_run_engine hace el barrido seguro con varias réplicas.
"""
from __future__ import annotations

import threading
import time

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)

_thread: threading.Thread | None = None
_stop = threading.Event()

PURGE_EVERY_SECONDS = 3600
_last_purge_at = 0.0


def _tick_once() -> int:
    from app.core.database import SessionLocal
    from app.services.agent_run_service import wake_due_runs

    db = SessionLocal()
    try:
        woken = wake_due_runs(db)
        _maybe_purge_files(db)
        return woken
    finally:
        db.close()


def _maybe_purge_files(db) -> None:
    """Retención de ficheros de ciclos (B1): barrido a lo sumo una vez por hora."""
    global _last_purge_at
    now = time.monotonic()
    if now - _last_purge_at < PURGE_EVERY_SECONDS:
        return
    _last_purge_at = now
    from app.services.run_file_service import purge_expired_run_files

    purged = purge_expired_run_files(db)
    if purged:
        logger.info("Retención de ficheros de ciclos: binarios purgados", extra_data={"purged": purged})


def _loop() -> None:
    interval = max(5, settings.RUNS_TICKER_INTERVAL_S)
    logger.info("Ticker de runs iniciado", extra_data={"interval_s": interval})
    while not _stop.wait(interval):
        try:
            woken = _tick_once()
            if woken:
                logger.info("Ticker de runs: ejecuciones reanudadas", extra_data={"woken": woken})
        except Exception as exc:
            logger.error("Fallo en ticker de runs", exc_info=exc)


def start_run_ticker() -> None:
    global _thread
    if not settings.RUNS_TICKER_ENABLED:
        logger.info("Ticker de runs desactivado (RUNS_TICKER_ENABLED=false)")
        return
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="kiril-run-ticker", daemon=True)
    _thread.start()


def stop_run_ticker() -> None:
    _stop.set()
