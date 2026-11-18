"""CWP 5.0 · servicio worker: el runtime 24/7 de los agentes.

Corre aparte del backend web (``python -m app.worker``) para que todos los agentes de todas
las empresas y departamentos trabajen siempre, haya o no alguien conectado, y para que un
pico de peticiones web no frene a los agentes (ni al revés).

Hace, cada RUNS_TICKER_INTERVAL_S segundos y departamento por departamento (cola justa y
cuotas por empresa): reanudar ciclos con espera vencida, tareas programadas, colas continuas,
eventos MCP, expedientes, mensajería entre agentes (también la señal de Redis) y Spider.
Deja un latido en CWP_WORKER_HEARTBEAT_FILE para el healthcheck de Docker.
"""
from __future__ import annotations

import signal
import sys
import time

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger("cwp.worker")


def _wait_for_db(timeout_s: int = 180) -> None:
    from sqlalchemy import text

    from app.core.database import engine

    deadline = time.monotonic() + timeout_s
    while True:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1 FROM departments LIMIT 1"))
            return
        except Exception as exc:  # noqa: BLE001 — la BD o la migración 027 aún no están
            if time.monotonic() > deadline:
                raise SystemExit(f"Worker: la base de datos no está lista ({exc})") from exc
            time.sleep(3)


def main() -> int:
    from app.services import run_ticker
    from app.services.agent_bus import start_bus_listener, stop_bus_listener

    _wait_for_db()

    def _stop(*_):
        logger.info("Worker: parada solicitada")
        run_ticker.stop_run_ticker()
        stop_bus_listener()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    logger.info("Worker CWP 5.0 iniciado", extra_data={"interval_s": settings.RUNS_TICKER_INTERVAL_S})
    start_bus_listener()
    run_ticker._heartbeat()
    run_ticker.run_forever()
    return 0


def healthcheck(max_age_s: int | None = None) -> int:
    """Salud: latido reciente (≤ 3 intervalos)."""
    max_age_s = max_age_s or max(90, settings.RUNS_TICKER_INTERVAL_S * 3)
    try:
        with open(settings.CWP_WORKER_HEARTBEAT_FILE, encoding="utf-8") as fh:
            age = time.time() - int(fh.read().strip() or 0)
    except (OSError, ValueError):
        return 1
    return 0 if age <= max_age_s else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "health":
        raise SystemExit(healthcheck())
    raise SystemExit(main())
