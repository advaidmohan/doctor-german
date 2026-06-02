import json
import logging
from pathlib import Path

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.ensure_db import ensure_database_exists
from app.db.schema_migrate import ensure_sentence_schema, ensure_user_schema
from app.db.models import Base, Sentence, User, UserPlan, UserRole
from app.db.session import SessionLocal, engine
from app.services.auth_service import hash_password

logger = logging.getLogger("doctorgerman.db")

DEFAULT_SENTENCES = [
    {
        "id": "de-001",
        "text": "Guten Tag, wie geht es Ihnen?",
        "difficulty": "easy",
        "translation": "Good day, how are you?",
        "sort_order": 1,
    },
    {
        "id": "de-002",
        "text": "Ich lerne jeden Tag ein bisschen Deutsch.",
        "difficulty": "easy",
        "translation": "I learn a little German every day.",
        "sort_order": 2,
    },
    {
        "id": "de-003",
        "text": "Können Sie das bitte wiederholen?",
        "difficulty": "medium",
        "translation": "Can you please repeat that?",
        "sort_order": 3,
    },
    {
        "id": "de-004",
        "text": "Das Wetter ist heute wirklich schön.",
        "difficulty": "medium",
        "translation": "The weather is really nice today.",
        "sort_order": 4,
    },
    {
        "id": "de-005",
        "text": "Entschuldigung, ich habe Sie nicht verstanden.",
        "difficulty": "medium",
        "translation": "Sorry, I did not understand you.",
        "sort_order": 5,
    },
]


def _default_sentence_rows(lang: str = "de") -> list[dict]:
    path = settings.data_dir / f"sentences.{lang}.json"
    if not path.exists():
        return DEFAULT_SENTENCES
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    rows = list(data.get("sentences", []))[:5]
    if len(rows) < 5:
        return DEFAULT_SENTENCES
    return [
        {
            "id": s["id"],
            "text": s["text"],
            "difficulty": s.get("difficulty", "easy"),
            "translation": s.get("translation"),
            "sort_order": i + 1,
        }
        for i, s in enumerate(rows)
    ]


def ensure_tables() -> None:
    """Create users + sentences tables if they do not exist."""
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    needed = {User.__tablename__, Sentence.__tablename__}
    missing = needed - existing

    if missing:
        Base.metadata.create_all(bind=engine)
        logger.info("[2/3] Tables — created: %s", ", ".join(sorted(missing)))
    else:
        logger.info("[2/3] Tables — already exist (%s)", ", ".join(sorted(needed)))


def ensure_default_sentences(db: Session, lang: str = "de") -> int:
    """Insert any of the 5 default sentences that are not in the DB yet."""
    rows = _default_sentence_rows(lang)
    added = 0
    for row in rows:
        if db.get(Sentence, row["id"]):
            continue
        db.add(
            Sentence(
                id=row["id"],
                text=row["text"],
                difficulty=row["difficulty"],
                translation=row.get("translation"),
                lang=lang,
                sort_order=row["sort_order"],
                is_active=True,
                available_for_free=True,
                is_custom=False,
            )
        )
        added += 1

    if added:
        db.commit()

    total = db.scalar(select(func.count()).select_from(Sentence)) or 0
    logger.info(
        "[3/3] Sentences — %d in database (%d added this run, target %d)",
        total,
        added,
        len(rows),
    )
    return added


def ensure_admin_user(db: Session) -> bool:
    """
    Ensure an admin account from .env exists.
    Creates one if missing; updates password/email if .env admin email has no account yet.
    """
    email = settings.admin_email.strip().lower()
    password = settings.admin_password
    if not email or not password:
        logger.warning(
            "[3/3] Admin user — skipped (set DOCTOR_GERMAN_ADMIN_EMAIL and "
            "DOCTOR_GERMAN_ADMIN_PASSWORD in .env)"
        )
        return False

    by_email = db.scalar(select(User).where(User.email == email))
    if by_email:
        if by_email.role != UserRole.admin:
            by_email.role = UserRole.admin
            by_email.plan = UserPlan.pro
            db.commit()
            logger.info("[3/3] Admin user — promoted %s to admin", email)
        else:
            by_email.password_hash = hash_password(password)
            by_email.username = settings.admin_username
            by_email.is_active = True
            by_email.is_approved = True
            by_email.plan = UserPlan.pro
            db.commit()
            logger.info("[3/3] Admin user — synced password for %s", email)
        return False

    any_admin = db.scalar(select(User).where(User.role == UserRole.admin).limit(1))
    if any_admin:
        logger.info(
            "[3/3] Admin user — exists as %s (login with that email, or set "
            "DOCTOR_GERMAN_ADMIN_EMAIL to match)",
            any_admin.email,
        )
        return False

    user = User(
        email=email,
        username=settings.admin_username,
        password_hash=hash_password(password),
        role=UserRole.admin,
        is_active=True,
        is_approved=True,
        plan=UserPlan.pro,
    )
    db.add(user)
    db.commit()
    logger.info("[3/3] Admin user — created (%s)", email)
    return True


def ensure_default_data(db: Session) -> None:
    lang = "de"
    ensure_default_sentences(db, lang)
    ensure_admin_user(db)


def init_database() -> None:
    """
    Startup database bootstrap:
      1. Ensure PostgreSQL database exists (doctorgerman)
      2. Ensure tables exist (users, sentences)
      3. Ensure default data (5 sentences + admin user)
    """
    logger.info("Database bootstrap starting…")
    try:
        db_name = ensure_database_exists()
        ensure_tables()
        ensure_user_schema()
        ensure_sentence_schema()
        db = SessionLocal()
        try:
            ensure_default_data(db)
        finally:
            db.close()
        logger.info("Database bootstrap complete (db=%s)", db_name)
    except Exception as e:
        logger.error(
            "Database bootstrap failed. Check DOCTOR_GERMAN_DATABASE_URL in backend/.env "
            "(e.g. postgresql+psycopg2://postgres:password@localhost:15432/doctorgerman). "
            "Error: %s",
            e,
        )
        raise
