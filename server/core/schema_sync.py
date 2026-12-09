"""Startup schema synchronization for incremental releases."""

import logging
from sqlalchemy import text
from core.database import SessionLocal

logger = logging.getLogger("pantau")


def ensure_schema_columns() -> None:
    """Idempotently add new columns and tables introduced in incremental releases."""
    db = SessionLocal()
    try:
        has_auto_fix = db.execute(text("SHOW COLUMNS FROM servers LIKE 'auto_fix_enabled'")).first()
        if not has_auto_fix:
            db.execute(text("ALTER TABLE servers ADD COLUMN auto_fix_enabled SMALLINT NOT NULL DEFAULT 0"))
            has_legacy_heal = db.execute(text("SHOW COLUMNS FROM servers LIKE 'auto_heal_enabled'")).first()
            if has_legacy_heal:
                db.execute(text("UPDATE servers SET auto_fix_enabled = auto_heal_enabled WHERE auto_heal_enabled = 1"))
            db.commit()

        has_public_label = db.execute(text("SHOW COLUMNS FROM servers LIKE 'public_label'")).first()
        if not has_public_label:
            db.execute(text("ALTER TABLE servers ADD COLUMN public_label VARCHAR(120) NULL"))
            db.commit()

        has_af_status = db.execute(text("SHOW COLUMNS FROM server_problems LIKE 'auto_fix_status'")).first()
        if not has_af_status:
            db.execute(text("ALTER TABLE server_problems ADD COLUMN auto_fix_status VARCHAR(32) NULL"))
            db.commit()

        has_af_meta = db.execute(text("SHOW COLUMNS FROM server_problems LIKE 'auto_fix_meta'")).first()
        if not has_af_meta:
            db.execute(text("ALTER TABLE server_problems ADD COLUMN auto_fix_meta TEXT NULL"))
            db.commit()

        db.execute(text(
            "CREATE TABLE IF NOT EXISTS sessions ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " sid VARCHAR(64) NOT NULL,"
            " user_id INT NOT NULL,"
            " ip_address VARCHAR(45) NULL,"
            " user_agent VARCHAR(255) NULL,"
            " expires_at DATETIME NOT NULL,"
            " created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
            " PRIMARY KEY (id),"
            " UNIQUE KEY uq_sessions_sid (sid),"
            " KEY ix_sessions_user_id (user_id),"
            " KEY ix_sessions_expires_at (expires_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS early_warning_dismissals ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " server_id INT NOT NULL,"
            " risk_key VARCHAR(160) NOT NULL,"
            " dismissed_by VARCHAR(100) NOT NULL,"
            " reason VARCHAR(255) NULL,"
            " dismissed_at DATETIME NOT NULL,"
            " expires_at DATETIME NOT NULL,"
            " PRIMARY KEY (id),"
            " UNIQUE KEY uq_ew_dismiss_srv_key (server_id, risk_key),"
            " KEY ix_ew_dismiss_expires_at (expires_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to synchronize incremental schema columns")
    finally:
        db.close()
