import logging

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config.settings import settings

logger = logging.getLogger("doctorgerman.db")


def ensure_database_exists() -> str:
    """
    Connect to the maintenance DB (postgres) and create the app database if missing.
    Returns the application database name.
    """
    url = make_url(settings.database_url)
    db_name = url.database
    if not db_name:
        raise RuntimeError("DOCTOR_GERMAN_DATABASE_URL must include a database name")

    maintenance_db = settings.database_maintenance_name
    maint_url = url.set(database=maintenance_db)
    maint_engine = create_engine(maint_url, isolation_level="AUTOCOMMIT")

    try:
        with maint_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            ).scalar()
            if exists:
                logger.info("[1/3] Database %r — already exists", db_name)
                return db_name

            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
            logger.info("[1/3] Database %r — created", db_name)
            return db_name
    finally:
        maint_engine.dispose()
