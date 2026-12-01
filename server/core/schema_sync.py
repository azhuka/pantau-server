"""Startup schema synchronization for incremental releases."""

import logging
from sqlalchemy import text
from core.database import SessionLocal

logger = logging.getLogger("pantau")


def ensure_schema_columns() -> None:
    """Idempotently add new columns introduced in incremental releases."""
    db = SessionLocal()
    try:
        has_col = db.execute(text("SHOW COLUMNS FROM servers LIKE 'auto_heal_enabled'")).first()
        if not has_col:
            db.execute(text("ALTER TABLE servers ADD COLUMN auto_heal_enabled SMALLINT NOT NULL DEFAULT 0"))
            db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to synchronize incremental schema columns")
    finally:
        db.close()
