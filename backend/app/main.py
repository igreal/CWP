from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.init_db import init_db
from app.core.version import CWP_VERSION
from app.core.logger import get_logger
from app.api import auth, admin, access, platform, inbox, audit, runs, knowledge, org, workspace, department_apps
from app.api import cases, integrations, public, scheduled, superadmin, tenant_admin
from app.api import bandeja, discovery, messaging, departments, packages, generator
from app.api import documents, workspace_db, setup, web_internal, lifecycle, governance, biblioteca, cerebro_internal
from app.api import salas
from app.api import tickets
from app.api.internal_governance import internal as internal_governance

logger = get_logger(__name__)
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando CWP API", extra_data={"environment": settings.ENVIRONMENT})
    # Fail-closed: en production, sin la configuración obligatoria no se arranca.
    from app.core.startup_checks import ensure_production_config

    ensure_production_config()
    await init_db()
    from app.services.run_ticker import start_run_ticker, stop_run_ticker

    start_run_ticker()
    from app.services.agent_bus import start_bus_listener, stop_bus_listener

    if settings.RUNS_TICKER_ENABLED:
        # CWP 5.0: en Docker el worker escucha el bus; el backend web solo despacha al publicar.
        start_bus_listener()
    yield
    stop_bus_listener()
    stop_run_ticker()
    logger.info("Cerrando CWP API")


app = FastAPI(
    title="CWP API",
    description="Plataforma de agentes gobernados — control plane",
    version=CWP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.APP_SECURITY_MODE != "production" else None,
    redoc_url="/redoc" if settings.APP_SECURITY_MODE != "production" else None,
)

# CWP10 G5: observabilidad opt-in (no-op si OTEL_ENABLED=false)
from app.core.otel import init_otel
init_otel(app)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

from app.core.tenant_middleware import TenantMiddleware  # noqa: E402

app.add_middleware(TenantMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-CSRF-Token", "X-Access-Token", "X-Refresh-Token"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "cwp-api", "version": CWP_VERSION}


@app.get("/health/ready")
async def health_ready():
    from sqlalchemy import text

    from app.core.database import engine

    checks: dict[str, str] = {}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"
    try:
        # El cliente ya configurado, no uno nuevo: el de la aplicacion lleva las
        # credenciales de Entra ID y crear otro aqui solo comprueba una conexion
        # que nadie usa (daba "Authentication required" con el backend sano).
        # Además get_redis_client reintenta si el primer intento falló al arrancar.
        from app.core.security import get_redis_client

        redis_client = get_redis_client()
        if redis_client is None:
            raise RuntimeError("cliente de Redis no disponible")
        redis_client.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"
    ready = all(value == "ok" for value in checks.values())
    return {"status": "ok" if ready else "degraded", "service": "cwp-api", "checks": checks}


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
# Entra ID (si se activa) redirige a <PUBLIC_BACKEND_BASE_URL>/oauth/callback
app.add_api_route(
    "/oauth/callback",
    auth.microsoft_oauth_callback,
    methods=["GET"],
    include_in_schema=False,
    name="microsoft_oauth_callback_entra",
)
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(access.router, prefix="/api/access", tags=["access"])
app.include_router(platform.router, prefix="/api/platform", tags=["platform"])
app.include_router(knowledge.router, prefix="/api/platform", tags=["knowledge"])
app.include_router(inbox.router, prefix="/api/inbox", tags=["inbox"])
app.include_router(workspace.router, prefix="/api/inbox", tags=["agent workspace"])
app.include_router(workspace.office_router, prefix="/api/office", tags=["agent workspace · onlyoffice"])
app.include_router(department_apps.router, prefix="/api/department-apps", tags=["apps de departamento"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(runs.router, prefix="/api", tags=["runs"])
app.include_router(org.router, prefix="/api/org", tags=["organizacion"])
# Multiempresa y comercialización
app.include_router(public.router, prefix="/api/public", tags=["plataforma pública"])
app.include_router(tenant_admin.router, prefix="/api/tenant", tags=["empresa"])
app.include_router(integrations.router, prefix="/api/tenant/integraciones", tags=["empresa"])
app.include_router(scheduled.router, prefix="/api/programadas", tags=["tareas programadas"])
app.include_router(cases.router, prefix="/api/expedientes", tags=["expedientes"])
app.include_router(bandeja.router, prefix="/api/bandeja", tags=["mi inbox · bandeja"])
app.include_router(salas.router, prefix="/api/salas", tags=["salas de discusión"])
app.include_router(tickets.router, prefix="/api/tickets", tags=["tickets"])
app.include_router(messaging.router, prefix="/api/mensajeria", tags=["mensajería entre agentes"])
# CWP 3.0 Spider
app.include_router(discovery.router, prefix="/api/descubrimiento", tags=["spider · descubrimiento"])
app.include_router(discovery.transform_router, prefix="/api/transformacion", tags=["spider · transformación"])
app.include_router(superadmin.router, prefix="/api/superadmin", tags=["operador de la plataforma"])
app.include_router(departments.router, prefix="/api", tags=["departamentos y contexto"])
app.include_router(packages.router, prefix="/api/superadmin", tags=["paquetes .cwpkg y cuotas"])
app.include_router(generator.router, prefix="/api", tags=["generador · Mini-yo"])
app.include_router(documents.router, prefix="/api/documentos", tags=["mis documentos"])
app.include_router(biblioteca.router, prefix="/api/biblioteca", tags=["mis documentos · biblioteca"])
app.include_router(documents.internal, prefix="/api/internal/documentos", tags=["documentos · agentes"])
app.include_router(workspace_db.internal, prefix="/api/internal/db", tags=["workspace db · agentes"])
app.include_router(setup.router, prefix="/api/setup", tags=["onboarding"])
app.include_router(lifecycle.router, prefix="/api/lifecycle", tags=["ciclo de vida"])
app.include_router(governance.router, prefix="/api/gobierno", tags=["gobernanza"])
app.include_router(internal_governance, prefix="/api/internal/gobierno", tags=["interno:gobernanza"])
app.include_router(web_internal.internal, prefix="/api/internal/web", tags=["sitio web · agentes"])
app.include_router(cerebro_internal.internal, prefix="/api/internal/cerebro", tags=["interno:cerebro"])
