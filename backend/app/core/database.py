from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings
from app.core import db_types  # noqa: F401  — tipos portables (PostgreSQL por defecto; NVARCHAR si MSSQL)
from app.core import db_token

# Con identidad administrada el token lo pedimos nosotros: el driver ODBC lo
# buscaria en IMDS, que no existe en Container Apps. Ver app/core/db_token.py.
_url = db_token.prepare_url(settings.DATABASE_URL)

# fast_executemany es un atributo de pyodbc: solo aplica a SQL Server.
_engine_kwargs: dict = {}
if _url.startswith("mssql"):
    _engine_kwargs["connect_args"] = {"fast_executemany": True}

engine = create_engine(
    _url,
    pool_pre_ping=True,
    pool_size=8,
    max_overflow=12,
    echo=False,
    **_engine_kwargs,
)

if db_token.uses_managed_identity(settings.DATABASE_URL):
    db_token.register_token_provider(engine)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
        if db.is_active and (db.dirty or db.new or db.deleted):
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
