"""Startup schema synchronization for incremental releases."""

import logging
from sqlalchemy import text
from core.database import SessionLocal, engine
from models.site_db import ServerDbProfile, ServerSite

logger = logging.getLogger("pantau")


def ensure_schema_columns() -> None:
    """Idempotently add new columns and tables introduced in incremental releases."""
    ServerSite.__table__.create(bind=engine, checkfirst=True)
    ServerDbProfile.__table__.create(bind=engine, checkfirst=True)
    db = SessionLocal()
    try:
        has_auto_fix = db.execute(text("SHOW COLUMNS FROM servers LIKE 'auto_fix_enabled'")).first()
        if not has_auto_fix:
            db.execute(text("ALTER TABLE servers ADD COLUMN auto_fix_enabled SMALLINT NOT NULL DEFAULT 0"))
            has_legacy_heal = db.execute(text("SHOW COLUMNS FROM servers LIKE 'auto_heal_enabled'")).first()
            if has_legacy_heal:
                db.execute(text("UPDATE servers SET auto_fix_enabled = auto_heal_enabled WHERE auto_heal_enabled = 1"))
            db.commit()

        has_af_status = db.execute(text("SHOW COLUMNS FROM server_problems LIKE 'auto_fix_status'")).first()
        if not has_af_status:
            db.execute(text("ALTER TABLE server_problems ADD COLUMN auto_fix_status VARCHAR(32) NULL"))
            db.commit()

        has_af_meta = db.execute(text("SHOW COLUMNS FROM server_problems LIKE 'auto_fix_meta'")).first()
        if not has_af_meta:
            db.execute(text("ALTER TABLE server_problems ADD COLUMN auto_fix_meta TEXT NULL"))
            db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to synchronize incremental schema columns")
    finally:
        db.close()
