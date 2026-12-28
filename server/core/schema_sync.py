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

        # Idempotent migration: standardize severity values to high / average / warning (+ info as Notice)
        db.execute(text("UPDATE server_problems SET severity = 'high' WHERE severity = 'danger'"))
        db.execute(text("UPDATE server_problems SET severity = 'average' WHERE severity = 'critical'"))
        db.commit()

        # Idempotent migration: rename asset tier column -> environment (production_core / production_standard / non_production)
        for tbl in ("servers", "probe_targets", "network_devices"):
            has_env = db.execute(text(f"SHOW COLUMNS FROM {tbl} LIKE 'environment'")).first()
            if not has_env:
                db.execute(text(f"ALTER TABLE {tbl} ADD COLUMN environment VARCHAR(32) NOT NULL DEFAULT 'production_core'"))
                has_legacy_tier = db.execute(text(f"SHOW COLUMNS FROM {tbl} LIKE 'tier'")).first()
                if has_legacy_tier:
                    db.execute(text(
                        f"UPDATE {tbl} SET environment = CASE tier "
                        "WHEN 3 THEN 'production_standard' "
                        "WHEN 2 THEN 'non_production' "
                        "ELSE 'production_core' END"
                    ))
                    db.execute(text(f"ALTER TABLE {tbl} DROP COLUMN tier"))
                db.commit()

        has_nd_id = db.execute(text("SHOW COLUMNS FROM server_problems LIKE 'network_device_id'")).first()
        if not has_nd_id:
            db.execute(text("ALTER TABLE server_problems ADD COLUMN network_device_id INT NULL, ADD KEY ix_server_problems_nd_id (network_device_id)"))
            db.commit()

        for col_name, col_ddl in (
            ("ai_analysis", "TEXT NULL"),
            ("ai_status", "VARCHAR(24) NULL, ADD KEY ix_server_problems_ai_status (ai_status)"),
            ("ai_error", "VARCHAR(255) NULL"),
            ("ai_analyzed_at", "DATETIME NULL"),
        ):
            if not db.execute(text(f"SHOW COLUMNS FROM server_problems LIKE '{col_name}'")).first():
                db.execute(text(f"ALTER TABLE server_problems ADD COLUMN {col_name} {col_ddl}"))
                db.commit()

        for col_name, col_ddl in (
            ("ai_health_analysis", "TEXT NULL"),
            ("ai_health_status", "VARCHAR(24) NULL"),
            ("ai_health_error", "VARCHAR(255) NULL"),
            ("ai_health_fingerprint", "VARCHAR(64) NULL"),
            ("ai_health_analyzed_at", "DATETIME NULL"),
        ):
            if not db.execute(text(f"SHOW COLUMNS FROM server_extras LIKE '{col_name}'")).first():
                db.execute(text(f"ALTER TABLE server_extras ADD COLUMN {col_name} {col_ddl}"))
                db.commit()

        has_fim_excl = db.execute(text("SHOW COLUMNS FROM fim_paths LIKE 'excludes'")).first()
        if not has_fim_excl:
            db.execute(text("ALTER TABLE fim_paths ADD COLUMN excludes TEXT NULL"))
            db.commit()

        log_res_col = db.execute(text("SHOW COLUMNS FROM log_requests LIKE 'result'")).first()
        if log_res_col and str(log_res_col[1]).lower() == "text":
            db.execute(text("ALTER TABLE log_requests MODIFY COLUMN result MEDIUMTEXT NULL"))
            db.commit()

        cmd_action_col = db.execute(text("SHOW COLUMNS FROM commands LIKE 'action'")).first()
        if cmd_action_col and str(cmd_action_col[1]).lower() == "varchar(20)":
            db.execute(text("ALTER TABLE commands MODIFY COLUMN action VARCHAR(50) NOT NULL"))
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
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS network_devices ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " name VARCHAR(120) NOT NULL,"
            " ip_address VARCHAR(45) NOT NULL,"
            " snmp_port INT DEFAULT 161,"
            " snmp_version VARCHAR(8) DEFAULT 'v2c',"
            " snmp_community_enc TEXT NULL,"
            " snmp_v3_user VARCHAR(100) NULL,"
            " snmp_v3_auth_proto VARCHAR(16) NULL,"
            " snmp_v3_auth_pass_enc TEXT NULL,"
            " snmp_v3_priv_proto VARCHAR(16) NULL,"
            " snmp_v3_priv_pass_enc TEXT NULL,"
            " gateway_ip VARCHAR(45) NULL,"
            " group_name VARCHAR(64) NULL,"
            " environment VARCHAR(32) NOT NULL DEFAULT 'production_core',"
            " poll_interval_seconds INT DEFAULT 30,"
            " is_active SMALLINT DEFAULT 1,"
            " sys_name VARCHAR(255) NULL,"
            " sys_descr VARCHAR(500) NULL,"
            " sys_object_id VARCHAR(128) NULL,"
            " vendor VARCHAR(64) NULL,"
            " uptime_secs BIGINT NULL,"
            " cpu_pct FLOAT NULL,"
            " mem_total_mb FLOAT NULL,"
            " mem_used_mb FLOAT NULL,"
            " mem_pct FLOAT NULL,"
            " status VARCHAR(20) DEFAULT 'unknown',"
            " gateway_status VARCHAR(20) DEFAULT 'unknown',"
            " gateway_latency_ms FLOAT NULL,"
            " last_polled_at DATETIME NULL,"
            " last_error VARCHAR(255) NULL,"
            " notes TEXT NULL,"
            " created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
            " updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
            " PRIMARY KEY (id),"
            " KEY ix_nd_ip (ip_address)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS network_interfaces ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " device_id INT NOT NULL,"
            " if_index INT NOT NULL,"
            " if_name VARCHAR(120) NULL,"
            " if_descr VARCHAR(255) NULL,"
            " if_alias VARCHAR(255) NULL,"
            " if_type INT NULL,"
            " oper_status VARCHAR(16) DEFAULT 'unknown',"
            " admin_status VARCHAR(16) DEFAULT 'unknown',"
            " speed_mbps BIGINT NULL,"
            " isp_capacity_mbps FLOAT NULL,"
            " is_wan SMALLINT DEFAULT 0,"
            " is_monitored SMALLINT DEFAULT 1,"
            " in_bps BIGINT DEFAULT 0,"
            " out_bps BIGINT DEFAULT 0,"
            " in_errors BIGINT DEFAULT 0,"
            " out_errors BIGINT DEFAULT 0,"
            " in_discards BIGINT DEFAULT 0,"
            " out_discards BIGINT DEFAULT 0,"
            " last_in_octets BIGINT NULL,"
            " last_out_octets BIGINT NULL,"
            " last_counter_at DATETIME NULL,"
            " updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
            " PRIMARY KEY (id),"
            " UNIQUE KEY uq_ni_dev_idx (device_id, if_index),"
            " KEY ix_ni_device_id (device_id)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS network_metrics ("
            " id BIGINT NOT NULL AUTO_INCREMENT,"
            " device_id INT NOT NULL,"
            " interface_id INT NULL,"
            " recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
            " cpu_pct FLOAT NULL,"
            " mem_pct FLOAT NULL,"
            " in_bps BIGINT NULL,"
            " out_bps BIGINT NULL,"
            " gateway_latency_ms FLOAT NULL,"
            " PRIMARY KEY (id),"
            " KEY ix_nm_device_id (device_id),"
            " KEY ix_nm_interface_id (interface_id),"
            " KEY ix_nm_recorded_at (recorded_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS operator_messages ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " source_type VARCHAR(24) NOT NULL,"
            " priority VARCHAR(16) NOT NULL DEFAULT 'normal',"
            " asset_type VARCHAR(24) NOT NULL DEFAULT 'server',"
            " asset_id INT NULL,"
            " asset_name VARCHAR(160) NOT NULL,"
            " dedup_key VARCHAR(200) NOT NULL,"
            " title VARCHAR(255) NOT NULL,"
            " summary VARCHAR(500) NOT NULL,"
            " recommendation VARCHAR(500) NULL,"
            " workspace_tab VARCHAR(32) NULL,"
            " status VARCHAR(24) NOT NULL DEFAULT 'active',"
            " is_read SMALLINT NOT NULL DEFAULT 0,"
            " read_by VARCHAR(100) NULL,"
            " read_at DATETIME NULL,"
            " is_deleted SMALLINT NOT NULL DEFAULT 0,"
            " created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            " updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
            " PRIMARY KEY (id),"
            " KEY ix_om_source_type (source_type),"
            " KEY ix_om_priority (priority),"
            " KEY ix_om_asset_id (asset_id),"
            " KEY ix_om_dedup_key (dedup_key),"
            " KEY ix_om_status (status),"
            " KEY ix_om_is_read (is_read),"
            " KEY ix_om_is_deleted (is_deleted),"
            " KEY ix_om_created_at (created_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.execute(text(
            "CREATE TABLE IF NOT EXISTS trusted_ssh_sources ("
            " id INT NOT NULL AUTO_INCREMENT,"
            " server_id INT NULL,"
            " ssh_user VARCHAR(100) NOT NULL,"
            " source_ip VARCHAR(64) NOT NULL,"
            " scope VARCHAR(16) NOT NULL DEFAULT 'permanent',"
            " session_key VARCHAR(160) NULL,"
            " expires_at DATETIME NULL,"
            " reason VARCHAR(255) NULL,"
            " created_by VARCHAR(100) NOT NULL,"
            " created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            " PRIMARY KEY (id),"
            " KEY ix_tss_server_id (server_id),"
            " KEY ix_tss_ssh_user (ssh_user),"
            " KEY ix_tss_source_ip (source_ip),"
            " KEY ix_tss_session_key (session_key),"
            " KEY ix_tss_expires_at (expires_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to synchronize incremental schema columns")
    finally:
        db.close()
