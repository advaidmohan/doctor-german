import logging

from sqlalchemy import inspect, select, text

from app.config.settings import settings
from app.db.models import Sentence, User, UserPlan, UserRole
from app.db.session import SessionLocal, engine

logger = logging.getLogger("doctorgerman.db")

LEGACY_ADMIN_EMAIL = "admin@speechlab.ai"

# Seeded default sentence ids (keep in sync with app.db.init_db DEFAULT_SENTENCES)
DEFAULT_FREE_SENTENCE_IDS = frozenset(
    {"de-001", "de-002", "de-003", "de-004", "de-005"}
)


def ensure_user_schema() -> None:
    """Add columns introduced after first deploy (no Alembic)."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return

    columns = {c["name"] for c in inspector.get_columns("users")}
    if "is_approved" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN is_approved BOOLEAN NOT NULL DEFAULT false"
                )
            )
            conn.execute(
                text("UPDATE users SET is_approved = true WHERE role = 'admin'")
            )
        logger.info("Added users.is_approved column")

    if "plan" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN plan VARCHAR(16) NOT NULL DEFAULT 'free'"
                )
            )
            conn.execute(
                text("UPDATE users SET plan = 'pro' WHERE role = 'admin'")
            )
        logger.info("Added users.plan column")

    db = SessionLocal()
    try:
        for admin in db.scalars(select(User).where(User.role == UserRole.admin)):
            if not admin.is_approved:
                admin.is_approved = True
            if admin.plan != UserPlan.pro:
                admin.plan = UserPlan.pro
        db.commit()
    finally:
        db.close()

    ensure_brand_rebrand()


def ensure_brand_rebrand() -> None:
    """Migrate Speech Lab branding in existing user rows (email / admin username)."""
    db = SessionLocal()
    try:
        changed = False
        target_admin_email = settings.admin_email.strip().lower()
        target_admin_username = settings.admin_username.strip()

        for user in db.scalars(select(User)):
            if user.email.endswith("@speechlab.ai"):
                user.email = user.email.replace("@speechlab.ai", "@doctorgerman.ai")
                changed = True

        admin = db.scalar(select(User).where(User.email == target_admin_email))
        if admin is None:
            admin = db.scalar(select(User).where(User.email == LEGACY_ADMIN_EMAIL))

        if admin and admin.role == UserRole.admin and target_admin_username:
            if admin.username in ("admin", "speechlab", "speechlabs"):
                admin.username = target_admin_username
                changed = True
            if target_admin_email and admin.email != target_admin_email:
                admin.email = target_admin_email
                changed = True

        if changed:
            db.commit()
            logger.info("Applied Doctor German rebrand to user records")
    finally:
        db.close()


def ensure_sentence_schema() -> None:
    """Add sentence plan columns and seed free-tier flags on defaults."""
    inspector = inspect(engine)
    if "sentences" not in inspector.get_table_names():
        return

    columns = {c["name"] for c in inspector.get_columns("sentences")}

    if "available_for_free" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE sentences ADD COLUMN available_for_free "
                    "BOOLEAN NOT NULL DEFAULT false"
                )
            )
        logger.info("Added sentences.available_for_free column")

    if "is_custom" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE sentences ADD COLUMN is_custom "
                    "BOOLEAN NOT NULL DEFAULT false"
                )
            )
        logger.info("Added sentences.is_custom column")

    if "created_by_user_id" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE sentences ADD COLUMN created_by_user_id "
                    "VARCHAR(36)"
                )
            )
        logger.info("Added sentences.created_by_user_id column")

    db = SessionLocal()
    try:
        for row in db.scalars(select(Sentence).where(Sentence.is_custom.is_(False))):
            if row.id in DEFAULT_FREE_SENTENCE_IDS and not row.available_for_free:
                row.available_for_free = True
        db.commit()
    finally:
        db.close()
