"""Host dashboard system metrics and internal proc telemetry for Pantau Server."""

import logging
import os
import time
from datetime import datetime, timedelta
from core.time_utils import utcnow
from typing import Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session
from models.probe import ProbeTarget
from models.problem import ServerProblem
from models.server import Server

logger = logging.getLogger("pantau.system_service")

_SERVER_BOOT_TIME: int = int(time.time())
PROC_CACHE: dict = {"t": 0.0, "pt": 0.0, "cput": 0, "cpub": 0, "procs": {}}


def _proc_uptime() -> float:
    """Mengambil uptime host lokal dari /proc/uptime."""
    try:
        with open("/proc/uptime") as f:
            return float(f.read().split()[0])
    except OSError:
        return 0.0


def _proc_loadavg() -> list:
    """Mengambil load average 1, 5, 15 menit dari /proc/loadavg."""
    try:
        with open("/proc/loadavg") as f:
            return [float(x) for x in f.read().split()[:3]]
    except OSError:
        return []


def _proc_cpu() -> dict:
    """Mengambil utilisasi CPU host lokal dari /proc/stat."""
    now = time.time()
    try:
        with open("/proc/stat") as f:
            parts = f.readline().split()
    except OSError:
        return {"cpu_percent": None, "cores": os.cpu_count() or 1}
    if not parts or parts[0] != "cpu":
        return {"cpu_percent": None, "cores": os.cpu_count() or 1}
    vals = [int(x) for x in parts[1:8]]
    total = sum(vals)
    busy = total - (vals[3] + vals[4])  # idle + iowait
    pct = None
    prev_t = PROC_CACHE["t"]
    if not prev_t:
        time.sleep(0.12)
        try:
            with open("/proc/stat") as f:
                parts2 = f.readline().split()
            if parts2 and parts2[0] == "cpu":
                vals2 = [int(x) for x in parts2[1:8]]
                total2 = sum(vals2)
                busy2 = total2 - (vals2[3] + vals2[4])
                if total2 > total:
                    pct = round((busy2 - busy) / (total2 - total) * 100, 1)
                total, busy, now = total2, busy2, time.time()
        except OSError:
            pass
    if prev_t:
        dt = now - prev_t
        nt = total - PROC_CACHE["cput"]
        if dt > 0 and nt > 0:
            pct = round((busy - PROC_CACHE["cpub"]) / nt * 100, 1)
    PROC_CACHE["pt"], PROC_CACHE["t"] = prev_t, now
    PROC_CACHE["cput"], PROC_CACHE["cpub"] = total, busy
    return {"cpu_percent": pct, "cores": os.cpu_count() or 1}


def _proc_memory() -> dict:
    """Mengambil penggunaan memori RAM host lokal dari /proc/meminfo."""
    info = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                p = line.split()
                if len(p) >= 2:
                    info[p[0].rstrip(":")] = int(p[1])
    except OSError:
        return {}
    total = info.get("MemTotal", 0) * 1024
    avail = info.get("MemAvailable", info.get("MemFree", 0)) * 1024
    used = total - avail
    pct = round(used / total * 100, 1) if total else 0.0
    return {
        "total": total,
        "used": used,
        "free": avail,
        "percent": pct,
    }


def _proc_disks() -> list:
    """Mengambil penggunaan partisi disk penyimpanan host lokal."""
    mounts = []
    try:
        with open("/proc/mounts") as f:
            lines = f.readlines()
    except OSError:
        return mounts
    seen = set()
    for line in lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        dev, mp, fstype = parts[0], parts[1], parts[2]
        if not dev.startswith("/dev/"):
            continue
        if mp in seen or mp.startswith(("/boot", "/snap", "/var/lib/docker")):
            continue
        seen.add(mp)
        try:
            st = os.statvfs(mp)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        used = (st.f_blocks - st.f_bavail) * st.f_frsize
        pct = round(used / total * 100, 1) if total else 0.0
        mounts.append({
            "mount": mp,
            "fstype": fstype,
            "total": total,
            "used": used,
            "percent": pct,
        })
    return mounts[:8]


# ---------------------------------------------------------------------------
# Master Control: Inspeksi & Pemeliharaan Database
# ---------------------------------------------------------------------------
def get_database_status(db: Session) -> dict:
    """Mengambil status ukuran tabel basis data untuk Master Control."""
    try:
        query = text("""
            SELECT table_name AS `table`,
                   round(((data_length + index_length) / 1024 / 1024), 2) `size_mb`,
                   table_rows `rows`
            FROM information_schema.TABLES
            WHERE table_schema = DATABASE()
            ORDER BY (data_length + index_length) DESC;
        """)
        rows = db.execute(query).fetchall()
        tables = []
        total_size = 0.0
        for r in rows:
            size = float(r[1]) if r[1] is not None else 0.0
            tables.append({"table": r[0], "size_mb": size, "rows": int(r[2]) if r[2] is not None else 0})
            total_size += size
        return {"tables": tables, "total_size_mb": round(total_size, 2)}
    except Exception as e:
        logger.error("[Master Control] Gagal membaca status database: %s", e)
        return {"tables": [], "total_size_mb": 0.0}


def get_master_control_counts(db: Session) -> tuple[int, int]:
    """Return total servers and users count for Master Control status."""
    from models.user import User
    return db.query(Server).count(), db.query(User).count()


def build_public_status_summary(db: Session) -> dict:
    """Build public read-only operational status summary across assets and synthetic probes."""
    now = utcnow()
    cutoff = now - timedelta(seconds=60)

    servers = db.query(Server).filter(Server.is_active == 1).order_by(Server.hostname.asc()).all()
    active_probs = db.query(ServerProblem).filter(ServerProblem.resolved_at.is_(None)).all()
    probes = db.query(ProbeTarget).filter(ProbeTarget.is_active == 1).order_by(ProbeTarget.name.asc()).all()

    prob_by_srv: dict[int, list[ServerProblem]] = {}
    for p in active_probs:
        if not p.is_ignored:
            prob_by_srv.setdefault(p.server_id, []).append(p)

    assets_out = []
    down_count = 0
    degraded_count = 0
    maint_count = 0

    for s in servers:
        online = bool(s.last_seen and s.last_seen >= cutoff)
        if s.is_maintenance:
            st = "maintenance"
            maint_count += 1
        elif not online:
            st = "down"
            down_count += 1
        elif any(p.severity in ("danger", "critical") for p in prob_by_srv.get(s.id, [])):
            st = "degraded"
            degraded_count += 1
        else:
            st = "operational"
        assets_out.append({
            "hostname": s.hostname,
            "group": s.group_name or "Default",
            "status": st,
        })

    probes_out = [
        {
            "name": pr.name,
            "type": pr.probe_type,
            "status": pr.status or "unknown",
            "uptime_24h": round(pr.uptime_24h, 2) if pr.uptime_24h is not None else 100.0,
            "latency_ms": round(pr.last_latency_ms, 1) if pr.last_latency_ms is not None else None,
        }
        for pr in probes
    ]

    overall = "operational"
    if down_count > 0 or any(p["status"] == "down" for p in probes_out):
        overall = "major_outage" if down_count > 1 else "partial_outage"
    elif degraded_count > 0 or any(p["status"] == "degraded" for p in probes_out):
        overall = "degraded"

    return {
        "overall_status": overall,
        "generated_at": now.isoformat() + "Z",
        "counts": {
            "total_assets": len(assets_out),
            "operational": len(assets_out) - down_count - degraded_count - maint_count,
            "degraded": degraded_count,
            "down": down_count,
            "maintenance": maint_count,
        },
        "assets": assets_out,
        "probes": probes_out,
    }
