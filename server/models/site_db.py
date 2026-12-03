"""SQLAlchemy models for deployed Sites/Apps and local Database profiles per server."""

from sqlalchemy import Column, Integer, String, Text, SmallInteger, TIMESTAMP, ForeignKey, func
from sqlalchemy.dialects.mysql import INTEGER as MYSQL_INTEGER
from core.database import Base


class ServerSite(Base):
    """Deployed web application / site inventory per monitored server."""

    __tablename__ = "server_sites"

    id = Column(Integer, primary_key=True, index=True)
    server_id = Column(MYSQL_INTEGER(unsigned=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    app_name = Column(String(128), nullable=False)
    site_url = Column(String(255), nullable=False)
    web_server = Column(String(48), nullable=False, default="nginx")  # nginx, apache2, openlitespeed, nginx-proxy
    root_path = Column(String(512), nullable=False, default="/var/www")
    config_path = Column(String(512), nullable=True)
    upstream_target = Column(String(255), nullable=True)
    source = Column(String(16), nullable=False, default="auto")  # auto | manual
    is_overridden = Column(SmallInteger, default=0)
    is_deleted = Column(SmallInteger, default=0)  # Soft tombstone for auto-detected sites deleted by operator
    notes = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())


class ServerDbProfile(Base):
    """Saved local database connection profile executed through pantau-agent."""

    __tablename__ = "server_db_profiles"

    id = Column(Integer, primary_key=True, index=True)
    server_id = Column(MYSQL_INTEGER(unsigned=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    engine = Column(String(24), nullable=False, default="mysql")  # mysql (V1), postgresql (V2)
    host = Column(String(128), nullable=False, default="127.0.0.1")
    port = Column(Integer, nullable=False, default=3306)
    socket_path = Column(String(255), nullable=True)
    username = Column(String(100), nullable=False, default="root")
    password_encrypted = Column(Text, nullable=True)
    default_database = Column(String(128), nullable=True)
    created_by = Column(String(64), nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
