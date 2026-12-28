from core.time_utils import utcnow
from sqlalchemy import BigInteger, Column, DateTime, Float, Integer, SmallInteger, String, Text
from core.database import Base


class NetworkDevice(Base):
    """Universal SNMP-monitored network device (router, switch, firewall)."""

    __tablename__ = "network_devices"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(120), nullable=False)
    ip_address = Column(String(45), nullable=False, index=True)
    snmp_port = Column(Integer, default=161)
    snmp_version = Column(String(8), default="v2c")  # v2c | v3
    snmp_community_enc = Column(Text, nullable=True)
    snmp_v3_user = Column(String(100), nullable=True)
    snmp_v3_auth_proto = Column(String(16), nullable=True)  # SHA | MD5 | SHA256
    snmp_v3_auth_pass_enc = Column(Text, nullable=True)
    snmp_v3_priv_proto = Column(String(16), nullable=True)  # AES | DES
    snmp_v3_priv_pass_enc = Column(Text, nullable=True)

    gateway_ip = Column(String(45), nullable=True)
    group_name = Column(String(64), nullable=True)
    environment = Column(String(32), default="production_core", nullable=False)
    poll_interval_seconds = Column(Integer, default=30)
    is_active = Column(SmallInteger, default=1)

    # Auto-discovered attributes via SNMPv2-MIB & HOST-RESOURCES-MIB
    sys_name = Column(String(255), nullable=True)
    sys_descr = Column(String(500), nullable=True)
    sys_object_id = Column(String(128), nullable=True)
    vendor = Column(String(64), nullable=True)
    uptime_secs = Column(BigInteger, nullable=True)
    cpu_pct = Column(Float, nullable=True)
    mem_total_mb = Column(Float, nullable=True)
    mem_used_mb = Column(Float, nullable=True)
    mem_pct = Column(Float, nullable=True)

    status = Column(String(20), default="unknown")  # unknown | up | degraded | down
    gateway_status = Column(String(20), default="unknown")  # unknown | up | down
    gateway_latency_ms = Column(Float, nullable=True)
    last_polled_at = Column(DateTime, nullable=True)
    last_error = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class NetworkInterface(Base):
    """Discovered network device interface via IF-MIB (RFC 2863)."""

    __tablename__ = "network_interfaces"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_id = Column(Integer, index=True, nullable=False)
    if_index = Column(Integer, nullable=False)
    if_name = Column(String(120), nullable=True)
    if_descr = Column(String(255), nullable=True)
    if_alias = Column(String(255), nullable=True)
    if_type = Column(Integer, nullable=True)
    oper_status = Column(String(16), default="unknown")  # up | down | unknown
    admin_status = Column(String(16), default="unknown")  # up | down | unknown
    speed_mbps = Column(BigInteger, nullable=True)
    isp_capacity_mbps = Column(Float, nullable=True)
    is_wan = Column(SmallInteger, default=0)
    is_monitored = Column(SmallInteger, default=1)

    in_bps = Column(BigInteger, default=0)
    out_bps = Column(BigInteger, default=0)
    in_errors = Column(BigInteger, default=0)
    out_errors = Column(BigInteger, default=0)
    in_discards = Column(BigInteger, default=0)
    out_discards = Column(BigInteger, default=0)

    last_in_octets = Column(BigInteger, nullable=True)
    last_out_octets = Column(BigInteger, nullable=True)
    last_counter_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class NetworkMetric(Base):
    """Time-series telemetry sample for network devices and interfaces."""

    __tablename__ = "network_metrics"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    device_id = Column(Integer, index=True, nullable=False)
    interface_id = Column(Integer, index=True, nullable=True)
    recorded_at = Column(DateTime, default=utcnow, index=True)
    cpu_pct = Column(Float, nullable=True)
    mem_pct = Column(Float, nullable=True)
    in_bps = Column(BigInteger, nullable=True)
    out_bps = Column(BigInteger, nullable=True)
    gateway_latency_ms = Column(Float, nullable=True)
