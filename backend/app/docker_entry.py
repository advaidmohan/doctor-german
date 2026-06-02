"""
Docker bootstrap: wait for PostgreSQL, then run database/table/seed init.
Invoked by entrypoint.sh before uvicorn starts.
"""

from __future__ import annotations

import os
import sys
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config.settings import settings
from app.db.init_db import init_database
from app.logging_config import setup_logging


def wait_for_postgres(
    max_attempts: int | None = None,
    sleep_seconds: float | None = None,
) -> None:
    attempts = max_attempts if max_attempts is not None else int(
        os.environ.get("DOCTOR_GERMAN_DB_WAIT_ATTEMPTS", "60")
    )
    delay = sleep_seconds if sleep_seconds is not None else float(
        os.environ.get("DOCTOR_GERMAN_DB_WAIT_SLEEP", "2")
    )

    url = make_url(settings.database_url)
    maint_url = url.set(database=settings.database_maintenance_name)
    engine = create_engine(
        maint_url,
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )

    last_error: Exception | None = None
    try:
        for attempt in range(1, attempts + 1):
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                print(
                    f"PostgreSQL is ready (attempt {attempt}/{attempts})",
                    flush=True,
                )
                return
            except Exception as exc:
                last_error = exc
                print(
                    f"Waiting for PostgreSQL ({attempt}/{attempts}): {exc}",
                    flush=True,
                )
                if attempt < attempts:
                    time.sleep(delay)
    finally:
        engine.dispose()

    raise RuntimeError(
        f"PostgreSQL did not become ready after {attempts} attempts"
    ) from last_error


def main() -> None:
    setup_logging()
    wait_for_postgres()
    init_database()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Docker bootstrap failed: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
