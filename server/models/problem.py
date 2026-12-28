from sqlalchemy import Column, Integer, String, Text, DateTime, SmallInteger, ForeignKey, func
from core.database import Base

class ServerProblem(Base):
    __tablename__ = "server_problems"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    server_id = Column(Integer, index=True, nullable=True)
    probe_id = Column(Integer, index=True, nullable=True)
    network_device_id = Column(Integer, index=True, nullable=True)
    key = Column(String(160), nullable=False, index=True)
    severity = Column(String(10), nullable=False)  # high, average, warning (incidents), info (notice)
    message = Column(String(255), nullable=False)
    tip = Column(String(500), nullable=True)
    started_at = Column(DateTime, nullable=False, default=func.now())
    resolved_at = Column(DateTime, nullable=True, index=True)
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String(100), nullable=True)
    last_active_at = Column(DateTime, nullable=True)
    resolved_note = Column(String(100), nullable=True)
    is_ignored = Column(SmallInteger, default=0)
    ignored_until = Column(DateTime, nullable=True)
    ignored_by = Column(String(100), nullable=True)
    ignored_reason = Column(String(255), nullable=True)
    context = Column(Text, nullable=True)
    ignore_mode = Column(String(20), default="permanent")
    auto_fix_status = Column(String(32), nullable=True)
    auto_fix_meta = Column(Text, nullable=True)
    ai_analysis = Column(Text, nullable=True)
    ai_status = Column(String(24), nullable=True, index=True)
    ai_error = Column(String(255), nullable=True)
    ai_analyzed_at = Column(DateTime, nullable=True)

    @property
    def is_active(self) -> bool:
        return self.resolved_at is None


class EarlyWarningDismissal(Base):
    __tablename__ = "early_warning_dismissals"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    server_id = Column(Integer, index=True, nullable=False)
    risk_key = Column(String(160), nullable=False, index=True)
    dismissed_by = Column(String(100), nullable=False)
    reason = Column(String(255), nullable=True)
    dismissed_at = Column(DateTime, nullable=False, default=func.now())
    expires_at = Column(DateTime, nullable=False, index=True)


class OperatorMessage(Base):
    __tablename__ = "operator_messages"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    source_type = Column(String(24), nullable=False, index=True)  # early_warning, incident
    priority = Column(String(16), nullable=False, default="normal", index=True)  # important, normal
    asset_type = Column(String(24), nullable=False, default="server")  # server, endpoint, network_device
    asset_id = Column(Integer, nullable=True, index=True)
    asset_name = Column(String(160), nullable=False)
    dedup_key = Column(String(200), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    summary = Column(String(500), nullable=False)
    recommendation = Column(String(500), nullable=True)
    workspace_tab = Column(String(32), nullable=True)
    status = Column(String(24), nullable=False, default="active", index=True)  # active, dismissed, resolved
    is_read = Column(SmallInteger, nullable=False, default=0, index=True)
    read_by = Column(String(100), nullable=True)
    read_at = Column(DateTime, nullable=True)
    is_deleted = Column(SmallInteger, nullable=False, default=0, index=True)
    created_at = Column(DateTime, nullable=False, default=func.now(), index=True)
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())


class TrustedSshSource(Base):
    __tablename__ = "trusted_ssh_sources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    server_id = Column(Integer, nullable=True, index=True)
    ssh_user = Column(String(100), nullable=False, index=True)
    source_ip = Column(String(64), nullable=False, index=True)
    scope = Column(String(16), nullable=False, default="permanent")  # session | temporary | permanent
    session_key = Column(String(160), nullable=True, index=True)
    expires_at = Column(DateTime, nullable=True, index=True)
    reason = Column(String(255), nullable=True)
    created_by = Column(String(100), nullable=False)
    created_at = Column(DateTime, nullable=False, default=func.now())
