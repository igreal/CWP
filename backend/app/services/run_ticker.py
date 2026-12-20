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
import os

logger = get_logger(__name__)

_thread: threading.Thread | None = None
_stop = threading.Event()

PURGE_EVERY_SECONDS = 3600
_last_purge_at = 0.0

GOVERNANCE_EVERY_SECONDS = 300
_last_governance_at = 0.0

_last_fuentes_at = 0.0


def _tick_once() -> int:
    """CWP 5.0: barrido por departamento (cada uno en su contexto: aislamiento y RLS),
    en orden rotatorio (cola justa) y respetando las cuotas de cada empresa."""
    from app.services.agent_run_service import wake_due_runs
    from app.services.department_service import run_for_each_department
    from app.services import runtime_quota as Q
    from app.services.tenant_service import run_for_each_tenant
    from app.services import scheduled_tasks

    global _last_purge_at, _last_governance_at, _last_fuentes_at
    scheduled_tasks.note_tick_start()
    fuentes_tick = (
        settings.FUENTES_SYNC_EVERY_S > 0
        and time.monotonic() - _last_fuentes_at >= settings.FUENTES_SYNC_EVERY_S
    )
    if fuentes_tick:
        _last_fuentes_at = time.monotonic()
    purge = time.monotonic() - _last_purge_at >= PURGE_EVERY_SECONDS
    if purge:
        _last_purge_at = time.monotonic()
    governance_tick = time.monotonic() - _last_governance_at >= GOVERNANCE_EVERY_SECONDS
    if governance_tick:
        _last_governance_at = time.monotonic()
    total = {"woken": 0}

    def _budget(db, tid) -> None:
        try:
            Q.enforce_budget(db, tid)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.warning("Fallo revisando la cuota de IA", extra_data={"error": str(exc)})

    run_for_each_tenant(_budget)

    if governance_tick:
        def _governance(db, tid) -> None:
            """CWP10: risk_score vivo → bloqueo (G9), insights materializados
            (G7) y grafo de dependencias desde el bus (G12)."""
            from app.services import governance_service as gsvc
            try:
                gov = gsvc.get_governance(db, tid)
                blocked = gsvc.recompute_risk_scores(db, gov.risk_threshold)
                gsvc.materialize_insights(db)
                gsvc.detect_dependencies(db)
                db.commit()
                if blocked:
                    logger.warning("Releases bloqueadas por risk_score",
                                   extra_data={"agents": blocked})
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Fallo en el job de gobernanza", extra_data={"error": str(exc)})

        run_for_each_tenant(_governance)

        def _sla_breaches(db, tid) -> None:
            """Marca los SLA vencidos (sla_incumplido) fuera del camino de lectura."""
            from app.services import ticket_service as ts

            try:
                marked = ts.mark_due_breaches(db)
                db.commit()
                if marked:
                    logger.info("SLA de tickets marcados como incumplidos",
                                extra_data={"tickets": marked})
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Fallo marcando SLA de tickets", extra_data={"error": str(exc)})

        run_for_each_tenant(_sla_breaches)

        def _ticket_automations(db, tid) -> None:
            """Triggers de barrido: «programado» (cada N min), «al_vencer» y
            «sla_riesgo» sobre tickets vivos del tenant."""
            from app.services import ticket_service as ts

            try:
                fired = ts.run_scheduled_automations(db)
                db.commit()
                if any(fired.values()):
                    logger.info("Automatismos de tickets disparados",
                                extra_data=fired)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Fallo en automatismos programados de tickets",
                               extra_data={"error": str(exc)})

        run_for_each_tenant(_ticket_automations)

    if fuentes_tick:
        def _fuentes(db, tid) -> None:
            """Fuentes locales → área «fuentes» y exportación de «aprendizajes»."""
            try:
                from app.models.tenant import Tenant
                from app.services import fuentes_index

                t = db.get(Tenant, tid)
                if t is not None:
                    fuentes_index.sync_tenant(db, tid, t.slug)
            except Exception as exc:  # noqa: BLE001 — una empresa no frena al resto
                db.rollback()
                logger.warning("Fallo indexando fuentes locales", extra_data={"error": str(exc)})

        run_for_each_tenant(_fuentes)

    def _one(db, tid, did) -> None:
        _, _, paused = Q.limits(tid)
        if paused:
            return  # empresa en pausa (cuota o superadmin): no se lanza trabajo nuevo
        if Q.department_over_budget(db, tid, did):
            return
        total["woken"] += wake_due_runs(db) or 0
        try:
            from app.services.scheduled_tasks import fire_due_tasks

            fire_due_tasks(db)
        except Exception as exc:  # noqa: BLE001 — un departamento no frena al resto
            db.rollback()
            logger.warning("Fallo revisando tareas programadas", extra_data={"error": str(exc)})
        try:
            from app.services.case_service import dispatch_pending

            dispatch_pending(db)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.warning("Fallo despachando expedientes", extra_data={"error": str(exc)})
        try:
            from app.services.agent_bus import dispatch_pending as bus_dispatch

            bus_dispatch(db)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.warning("Fallo despachando la mensajería entre agentes", extra_data={"error": str(exc)})
        try:
            from app.services.discovery.pipeline import tick as spider_tick

            spider_tick(db)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.warning("Fallo en el ticker de Spider", extra_data={"error": str(exc)})

    run_for_each_department(_one, order=Q.fair_order)

    if purge:
        def _purge(db, tid) -> None:
            try:
                from app.services.discovery.pipeline import purge_retention

                purge_retention(db)
                db.commit()
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Fallo en la retención de Spider", extra_data={"error": str(exc)})
            try:
                # CWP10 G4: retención de evidencia configurable por empresa
                from app.services import governance_service as gsvc
                days = gsvc.get_governance(db, tid).evidence_retention_days
                n = gsvc.purge_evidence(db, days)
                db.commit()
                if n:
                    logger.info("Evidencia purgada por retención",
                                extra_data={"dias": days, "eventos": n})
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("Fallo en la retención de evidencia", extra_data={"error": str(exc)})
            _purge_files(db)

        run_for_each_tenant(_purge)
        _expire_trials()
    scheduled_tasks.note_tick_end()
    _heartbeat()
    return total["woken"]


def _heartbeat() -> None:
    """El servicio worker deja un latido para el healthcheck de Docker."""
    try:
        with open(settings.CWP_WORKER_HEARTBEAT_FILE, "w", encoding="utf-8") as fh:
            fh.write(str(int(time.time())))
    except OSError:
        pass


def _expire_trials() -> None:
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope
    from app.services.billing_service import expire_trials

    with system_scope():
        db = SessionLocal()
        try:
            n = expire_trials(db)
            if n:
                logger.info("Pruebas vencidas: empresas suspendidas", extra_data={"n": n})
        except Exception as exc:  # noqa: BLE001
            logger.warning("Fallo revisando pruebas vencidas", extra_data={"error": str(exc)})
        finally:
            db.close()


def _maybe_purge_files(db) -> None:
    """Compatibilidad: purga inmediata en el contexto actual."""
    _purge_files(db)


def _purge_files(db) -> None:
    """Retención de ficheros de ciclos (B1): barrido a lo sumo una vez por hora."""
    from app.services.run_file_service import purge_expired_run_files

    purged = purge_expired_run_files(db)
    if purged:
        logger.info("Retención de ficheros de ciclos: binarios purgados", extra_data={"purged": purged})


def run_forever() -> None:
    """Bucle del servicio worker (bloqueante)."""
    _stop.clear()
    _loop()


def _loop() -> None:
    interval = max(5, settings.RUNS_TICKER_INTERVAL_S)
    logger.info("Ticker de runs iniciado", extra_data={"interval_s": interval})
    while not _stop.wait(interval):
        try:
            woken = _tick_once()
            if woken:
                logger.info("Ticker de runs: ejecuciones reanudadas", extra_data={"woken": woken})
            _daily_usage_report()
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
    _thread = threading.Thread(target=_loop, name="cwp-run-ticker", daemon=True)
    _thread.start()


def stop_run_ticker() -> None:
    _stop.set()


# ─────────────────────────── Reporte diario de uso (CWP 8.0) ───────────────────────────

_LAST_REPORT_DAY = {"day": None}


def _daily_usage_report() -> None:
    """Reporta los usuarios activos del día a facturacion@cognitionworkers.com.

    Envía una vez al día (marca en memoria del worker). Sin SMTP configurado
    (CWP_SMTP_HOST/…) registra el informe en logs — no bloquea el ticker.
    """
    import smtplib
    import ssl
    from datetime import datetime, timedelta
    from email.mime.text import MIMEText

    today = datetime.utcnow().date()
    if _LAST_REPORT_DAY["day"] == today or datetime.utcnow().hour < 6:
        return  # ya enviado hoy o demasiado pronto
    try:
        from app.core.database import SessionLocal
        from app.models.user import User
        from sqlalchemy import func, text

        db = SessionLocal()
        try:
            desde = datetime.combine(today, datetime.min.time())
            activos = db.query(func.count(User.id)).filter(
                User.last_login_at >= desde).scalar() or 0
            total = db.query(func.count(User.id)).scalar() or 0
            empresas = db.execute(text(
                "SELECT slug, count(DISTINCT u.id) FROM tenants t "
                "LEFT JOIN tenant_memberships m ON m.tenant_id=t.id "
                "LEFT JOIN users u ON u.id=m.user_id AND u.last_login_at >= :d "
                "GROUP BY t.slug"), {"d": desde}).all()
        finally:
            db.close()
        lineas = [f"CWP · usuarios activos {today}", "",
                  f"Usuarios activos hoy: {activos}", f"Usuarios totales: {total}", ""]
        for slug, n in empresas:
            lineas.append(f"  {slug}: {n}")
        cuerpo = "\n".join(lineas)

        host = getattr(settings, "CWP_SMTP_HOST", "") or os.getenv("CWP_SMTP_HOST", "")
        if not host:
            logger.info("Reporte diario (sin SMTP)", extra_data={"activos": activos, "total": total})
            _LAST_REPORT_DAY["day"] = today
            return
        port = int(os.getenv("CWP_SMTP_PORT", "587"))
        msg = MIMEText(cuerpo, "plain", "utf-8")
        msg["Subject"] = f"CWP usuarios diarios · {today} · {activos} activos"
        msg["From"] = os.getenv("CWP_SMTP_FROM", "cwp@cognitionworkers.com")
        msg["To"] = "facturacion@cognitionworkers.com"
        ctx = ssl.create_default_context()
        s = smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) if port == 465             else smtplib.SMTP(host, port, timeout=30)
        if port != 465:
            s.starttls(context=ctx)
        user_ = os.getenv("CWP_SMTP_USER", "")
        if user_:
            s.login(user_, os.getenv("CWP_SMTP_PASSWORD", ""))
        s.sendmail(msg["From"], [msg["To"]], msg.as_string())
        s.quit()
        _LAST_REPORT_DAY["day"] = today
        logger.info("Reporte diario enviado", extra_data={"activos": activos})
    except Exception as exc:  # noqa: BLE001
        logger.warning("Reporte diario falló", extra_data={"error": str(exc)[:200]})
