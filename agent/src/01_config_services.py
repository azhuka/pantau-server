#!/usr/bin/env python3
"""
Agen Pantau v3.5 - Server Monitoring Agent (Production Package)
================================================================
- Auto-detect semua layanan listening (via sudo ss bila non-root)
- Health check dalam: HTTP response time, TCP response time
- Kinerja hardware/jaringan per siklus: CPU, load, memori, swap,
  disk, uptime, serta statistik interface (RX/TX + rate)
- Daftar akun user (login + sesi aktif) & unit layanan aktif
- Lapor ke Dashboard Pantau tiap interval
- Polling command dari Dashboard (restart/start/stop) dan eksekusi
  lewat wrapper /usr/local/sbin/pantau-restart (divalidasi + deny-list)
- Polling permintaan log layanan (journalctl / file syslog) dari
  Dashboard dan kirim hasil (hak baca journal via grup 'adm')

Instalasi (root):
    sudo bash package/install.sh

Config:
    /etc/pantau/config.json   (di-install idempotently oleh install.sh)
    fallback: config.json di direktori script

Environment variable (override config):
    MONITOR_SERVER_URL  - URL Dashboard Pantau
    MONITOR_API_KEY     - API Key server ini
    MONITOR_INTERVAL    - Interval laporan (detik)
"""

import fcntl
import base64
import glob
import grp
import hashlib
import http.client
import ipaddress
import json
import os
import platform
import pty
import pwd
import random
import re
import select
import shutil
import signal
import stat
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import traceback
import urllib.request
import urllib.error
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

IS_ROOT = os.geteuid() == 0

ALLOWED_SYSTEMCTL_ACTIONS = frozenset({"restart", "start", "stop", "reload", "enable", "disable"})
VALID_PROCESS_NAME_RE = re.compile(r'^[a-zA-Z0-9@._:\-]{1,64}$')

PANTAU_RESTART = "/usr/local/sbin/pantau-restart"
PANTAU_FIREWALL = "/usr/local/sbin/pantau-firewall"
PANTAU_FILE_CMD = "/usr/local/sbin/pantau-file"
PANTAU_USER_CMD = "/usr/local/sbin/pantau-user"
PANTAU_CRON_CMD = "/usr/local/sbin/pantau-cron"
PANTAU_SSL_CMD = "/usr/local/sbin/pantau-ssl"
SS_BIN = "/usr/bin/ss"
SYSLOG_FILE = "/var/log/syslog"
AUTH_FILE = "/var/log/auth.log"

_sudo_ss_warned = False


# Config
def load_config():
    base = {
        "server_url": "http://127.0.0.1:8400",
        "api_key": "",
        "interval_seconds": 5,
        "exclude_ports": [],
    }

    # Utamakan config produksi /etc/pantau, fallback config lokal
    for cfg_path in ("/etc/pantau/config.json", str(Path(__file__).parent / "config.json")):
        try:
            path = Path(cfg_path)
            if path.exists():
                with open(path) as f:
                    base.update(json.load(f))
                break
        except (PermissionError, OSError, json.JSONDecodeError) as e:
            print(f"[CONFIG] Failed to read {cfg_path}: {e}", file=sys.stderr)

    if v := os.environ.get("MONITOR_SERVER_URL"):
        base["server_url"] = v
    if v := os.environ.get("MONITOR_API_KEY"):
        base["api_key"] = v
    if v := os.environ.get("MONITOR_INTERVAL"):
        try:
            base["interval_seconds"] = max(5, int(v))
        except ValueError:
            pass

    if not base["api_key"]:
        print("[FATAL] API Key is not configured!")
        print("  Set MONITOR_API_KEY or populate /etc/pantau/config.json")
        sys.exit(1)

    return base


# Service detection
def _run_cmd(cmd: list[str], timeout: int = 5) -> "subprocess.CompletedProcess | None":
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def run_ss(args: list[str]):
    """
    Jalankan ss dengan visibilitas nama proses milik user lain.
    - root             : ss langsung
    - non-root + sudo  : sudo -n /usr/bin/ss (requirement deteksi lengkap)
    - lainnya          : fallback ss langsung (visibilitas terbatas)
    """
    if IS_ROOT:
        return _run_cmd([SS_BIN] + args)
    res = _run_cmd(["/usr/bin/sudo", "-n", SS_BIN] + args)
    if res is not None and res.returncode == 0:
        return res
    global _sudo_ss_warned
    if res is not None and res.returncode != 0 and not _sudo_ss_warned:
        _sudo_ss_warned = True
        print(f"[WARN] sudo ss failed (rc={res.returncode}), falling back to unprivileged ss: "
              f"{(res.stderr or '').strip()[:120]}")
    return _run_cmd([SS_BIN] + args)


def get_process_path(pid: int) -> str:
    try:
        if sys.platform.startswith("linux"):
            return os.readlink(f"/proc/{pid}/exe")
    except OSError:
        pass
    return ""


DEV_TOOL_NAME_HINTS = (
    "mainthread", "code-", "vscode", "electron", "jupyter",
    "chrome", "chromedriver", "google-chrome", "chromium", "selenium", "playwright", "pytest",
    "opencode", "agy", "antigravity",
)


def is_dev_tool(proc_name: str | None, pid: int | None) -> bool:
    """Filter tools dev (VS Code, Jupyter, test runners, dll) supaya tidak jadi service palsu."""
    if not proc_name:
        return False
    low = proc_name.lower()
    # Deteksi by nama — andal walau /proc milik user lain tidak bisa dibaca
    if any(hint in low for hint in DEV_TOOL_NAME_HINTS):
        return True
    if pid:
        path = get_process_path(pid)
        if ".vscode" in path or "vscode-server" in path:
            return True
        if "node" in path and "/usr/bin" not in path:
            return True
        if any(hint in path.lower() for hint in ("chrome", "chromedriver", "selenium", "playwright")):
            return True
    return False


def get_systemd_socket_service(port: int) -> str | None:
    """Temukan service pemilik socket listening via systemctl list-sockets secara dinamis (tanpa tebak-tebak port)."""
    try:
        res = subprocess.run(["systemctl", "list-sockets", "--no-legend"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            for line in res.stdout.strip().split("\n"):
                parts = line.split()
                if len(parts) >= 3 and f":{port}" in parts[0]:
                    svc = parts[2]
                    if svc.endswith(".service"):
                        svc = svc[:-8]
                    if svc and svc != "-":
                        return svc
    except Exception:
        pass
    return None


def normalize_process_name(name: str) -> str:
    mapping = {
        "sshd": "sshd", "ssh": "sshd", "nginx": "nginx",
        "apache2": "apache2", "httpd": "httpd",
        "mysqld": "mysql", "mariadbd": "mysql",
        "postgres": "postgresql", "postgresql": "postgresql",
        "redis-server": "redis", "redis": "redis",
        "dockerd": "docker", "docker": "docker",
        "node": "nodejs", "python3": "python", "uvicorn": "uvicorn",
        "gunicorn": "gunicorn", "cron": "cron", "crond": "cron",
        "rsyslogd": "rsyslog", "chronyd": "ntp", "ntpd": "ntp",
        "mariadb-server": "mariadb",
        "master": "smtpd", "postfix": "smtpd",
        "zabbix_agent2": "zabbix-agent2", "zabbix_agent": "zabbix-agent",
        "zabbix-agent2": "zabbix-agent2", "zabbix-agent": "zabbix-agent",
    }
    lower = name.lower()
    for key, val in mapping.items():
        if key in lower:
            return val
    return name


def get_systemd_unit_from_pid(pid: int | None) -> str | None:
    """Ekstrak nama unit systemd dari /proc/<pid>/cgroup secara akurat."""
    if not pid:
        return None
    try:
        with open(f"/proc/{pid}/cgroup", "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                m = re.search(r'/([^/]+)\.service', line)
                if m:
                    unit = m.group(1)
                    if not unit.startswith("session-") and not unit.startswith("user@"):
                        return unit
    except Exception:
        pass
    return None


def parse_ss_listening() -> list[dict]:
    result = run_ss(["-tlnp"])
    if result is None:
        return []

    EPHEMERAL_START = 32768
    services = []
    for line in result.stdout.strip().split("\n")[1:]:
        if not line.strip():
            continue
        port_match = re.search(r':(\d+)\s', line)
        if not port_match:
            continue
        port = int(port_match.group(1))

        proc_match = re.search(r'users:\(\("([^"]+)"', line)
        proc_name = proc_match.group(1) if proc_match else None
        pid_match = re.search(r'pid=(\d+)', line)
        pid = int(pid_match.group(1)) if pid_match else None

        if is_dev_tool(proc_name, pid):
            continue

        unit_name = get_systemd_unit_from_pid(pid)
        socket_svc = None
        if not proc_name:
            socket_svc = get_systemd_socket_service(port)
            if socket_svc:
                proc_name = socket_svc
            else:
                proc_name = f"port-{port}"

        # Abaikan port ephemeral (>= 32768) jika bukan unit service systemd resmi
        if port >= EPHEMERAL_START and not unit_name and not socket_svc:
            continue

        if unit_name:
            proc_name = normalize_process_name(unit_name)
        else:
            proc_name = normalize_process_name(proc_name)

        bind_match = re.search(r'(\S+):' + str(port) + r'\s', line)
        bind_addr = bind_match.group(1) if bind_match else "0.0.0.0"

        services.append({
            "port": port,
            "process_name": proc_name,
            "service_name": proc_name,
            "bind_address": bind_addr,
        })
    return services


def count_established(port: int) -> int:
    result = run_ss(["-tn", "state", "established", f"( sport = :{port} )"])
    if result is None:
        return 0
    lines = [l for l in result.stdout.strip().split("\n") if l.strip()]
    return max(0, len(lines) - 1)


def is_web_port(port: int) -> bool:
    """Port umum untuk web service."""
    return port in (80, 443, 8080, 8443, 8081, 8082, 3000, 5000)


# Internal health checks
def _connect_host(addr: str | None) -> str:
    """
    Normalisasi bind address dari `ss` untuk dipakai koneksi health check.
    - potong suffix interface: '127.0.0.53%lo' -> '127.0.0.53'
    - buka kurung IPv6:        '[::1]' -> '::1'
    - wildcard dipetakan ke localhost
    """
    if not addr:
        return "127.0.0.1"
    if "%" in addr:
        addr = addr.split("%", 1)[0]
    addr = addr.strip().lstrip("[").rstrip("]")
    if addr in ("0.0.0.0", "::", "*", ""):
        return "127.0.0.1"
    if addr == "::1":
        return "::1"
    return addr


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirect TIDAK diikuti oleh health check.

    Probe harus menilai web server-nya sendiri, bukan isi halaman yang
    dialingihkan. Mengikuti redirect pernah membuat nginx yang `active`
    ditandai `down`: 301 -> https://domain-publik, lalu probe ikut gagal
    karena DNS/CDN publik tidak terjangkau dari server tersebut.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# ProxyHandler({}) mematikan proxies dari environment (http_proxy/https_proxy).
# Tanpa ini probe bisa keluar lewat proxy dan mengukur koneksi proxy, bukan
# service lokal yang sedang diukur.
_ssl_ctx = ssl._create_unverified_context() if hasattr(ssl, "_create_unverified_context") else None
_HTTP_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=_ssl_ctx) if _ssl_ctx else urllib.request.HTTPSHandler(),
    _NoRedirect
)

# Server membalas lalu menutup koneksi tanpa HTTP response yang valid
# (port nginx dibuka dengan `return 444`, keepalive salah, dsb). Port-nya
# hidup, jadi ini BUKAN "service mati" - hanya respons halamannya tidak benar.
_HTTP_BAD_RESPONSE = (
    http.client.RemoteDisconnected,
    http.client.BadStatusLine,
    http.client.IncompleteRead,
    http.client.ResponseNotReady,
    http.client.LineTooLong,
)

# TCP-nya sendiri gagal: ini baru service yang benar-benar tidak melayani.
_CONNECT_FAIL = (
    ConnectionRefusedError,
    ConnectionResetError,
    socket.timeout,
    TimeoutError,
    socket.gaierror,
    OSError,
)


def http_health_check(port: int, addr: str) -> dict:
    """
    HTTP health check: GET / tanpa follow redirect, ukur response time.

    Return: {response_time_ms, health_message, healthy}

    Setiap respons HTTP (200/301/403/404/500) berarti web server hidup dan
    dihitung `healthy` - yang penting service-nya melayani atau tidak.
    hanya kalau tidak ada satu byte pun yang kembali, atau handshake TLS gagal
    total karena sertifikat tidak bisa diverifikasi.
    """
    scheme = "https" if port in (443, 8443) else "http"
    host = _connect_host(addr)
    url = f"{scheme}://{host}:{port}/"

    start = time.monotonic()
    try:
        req = urllib.request.Request(url, method="GET")
        req.add_header("Host", f"{host}:{port}")
        req.add_header("User-Agent", "pantau-agent/health-check")
        req.add_header("Connection", "close")
        with _HTTP_OPENER.open(req, timeout=5) as resp:
            elapsed = (time.monotonic() - start) * 1000
            code = resp.status
            note = ""
            if code >= 500:
                note = " (error page, service alive)"
            elif code in (301, 302, 307, 308):
                note = " (redirect, service alive)"
            return {
                "response_time_ms": int(elapsed),
                "health_message": f"HTTP {code}{note}",
                "healthy": True,
            }
    except urllib.error.HTTPError as e:
        # 4xx/5xx tetap berarti ada proses yang melayani di port ini.
        elapsed = (time.monotonic() - start) * 1000
        return {
            "response_time_ms": int(elapsed),
            "health_message": f"HTTP {e.code} (service alive)",
            "healthy": True,
        }
    except _HTTP_BAD_RESPONSE as e:
        # TCP connect jalan, tapi tidak ada HTTP response yang benar.
        elapsed = (time.monotonic() - start) * 1000
        return {
            "response_time_ms": int(elapsed),
            "health_message": f"Port open, invalid HTTP response: {type(e).__name__}",
            "healthy": True,
        }
    except ssl.SSLError as e:
        elapsed = (time.monotonic() - start) * 1000
        # TLS handshake gagal: port hidup, sertifikat/HTTPS-nya yang bermasalah.
        return {
            "response_time_ms": int(elapsed),
            "health_message": f"TLS failed ({e.reason or type(e).__name__}), service alive",
            "healthy": True,
        }
    except (urllib.error.URLError, OSError, ValueError) as e:
        elapsed = (time.monotonic() - start) * 1000
        reason = getattr(e, "reason", None)
        if isinstance(reason, ssl.SSLError):
            return {
                "response_time_ms": int(elapsed),
                "health_message": f"TLS failed ({reason.reason or type(reason).__name__}), service alive",
                "healthy": True,
            }
        if isinstance(reason, _HTTP_BAD_RESPONSE):
            return {
                "response_time_ms": int(elapsed),
                "health_message": f"Port open, invalid HTTP response: {type(reason).__name__}",
                "healthy": True,
            }
        if isinstance(reason, _CONNECT_FAIL):
            return {
                "response_time_ms": int(elapsed),
                "health_message": f"Connection refused / unreachable: {reason}",
                "healthy": False,
            }
        return {
            "response_time_ms": int(elapsed),
            "health_message": f"Connection failed: {e}",
            "healthy": False,
        }


# Jumlah kegagalan probe berurutan sebelum sebuah service ditandai "down"
# (anti-flapping; port yang benar-benar hilang tetap down via laporan tak-lengkap).
SERVICE_DOWN_AFTER_FAILS = 3

# Streak kegagalan probe per port (persist antar siklus proses agen).
_svc_fail_streak: dict[int, int] = {}
# Cache HTTP health check agar tidak membanjiri access log tiap 5 detik (probe ulang tiap 30s saat sehat).
_HTTP_HEALTH_CACHE: dict[tuple[int, str], tuple[float, dict]] = {}
HTTP_HEALTH_CACHE_SECS = 30.0

# Wrapper sudo sempit yang dipasang install.sh (hak minimum, idempoten).
PANTAU_APT_CMD = "/usr/local/sbin/pantau-apt"
PANTAU_HISTORY_CMD = "/usr/local/sbin/pantau-history"
PANTAU_HOST_CMD = "/usr/local/sbin/pantau-host"
PANTAU_SHELL_CMD = "/usr/local/sbin/pantau-shell"

# Kuota output apt update/upgrade (praktis penuh; MEDIUMTEXT baseline 16MB,
# streaming server punya kuota sama).
APT_AGENT_OUTPUT_MAX = 4_000_000

# Tampilan LIVE hanya ekor output (seperti `tail -f`); hasil final tetap penuh.
APT_PROGRESS_TAIL_CHARS = 200_000

# Terminal Bawaan: shell interaktif non-root ('operator') terdedikasi dengan eskalasi sudo. Berjalan di pty
# sehingga echo/warna/SIGINT berperilaku seperti SSH.
SHELL_TIMEOUT_SECS = 8 * 3600          # 8 jam; admin boleh stepping away
SHELL_OUTPUT_MAX = 8_000_000           # kuota output satu sesi shell
SHELL_PROGRESS_TAIL_CHARS = 250_000
SHELL_IDLE_POLL_SECS = 0.15            # jeda antar-pendelikan stdin dari dashboard (responsif)
# Shell harus terasa "langsung": kirim output tiap ada perubahan (tahanminimal
# 120ms supaya satu ketikan tidak jadi 10 request), bukan dikelompokkan 1,2 dtk
# seperti apt. Didukung polling 250ms di sisi dashboard.
SHELL_POST_MIN_SECS = 0.12

# Versi agen, dikirim ke dashboard di tiap laporan (badge "agen vX.Y").
AGENT_VERSION = "0.4.37"


def run_health_check(svc: dict) -> dict:
    """Health check sesuai jenis service tanpa memicu log spam lokal."""
    port = svc["port"]
    addr = svc.get("bind_address", "0.0.0.0")
    if is_web_port(port):
        key = (port, addr)
        now = time.monotonic()
        cached = _HTTP_HEALTH_CACHE.get(key)
        if cached and cached[1].get("healthy") and (now - cached[0]) < HTTP_HEALTH_CACHE_SECS:
            return cached[1]
        res = http_health_check(port, addr)
        _HTTP_HEALTH_CACHE[key] = (now, res)
        return res
    # Non-web local services (e.g. sshd, mysql, postgres): ss -tlnp already confirmed LISTEN state;
    # opening/closing raw TCP connections every 5s pollutes auth.log and increments DB Aborted_connects.
    return {
        "response_time_ms": 0,
        "health_message": "Socket listening (local)",
        "healthy": True,
    }


def detect_all_services() -> list[dict]:
    listening = parse_ss_listening()

    seen_ports = set()
    unique = []
    for svc in listening:
        if svc["port"] in seen_ports:
            continue
        seen_ports.add(svc["port"])

        svc["active_connections"] = count_established(svc["port"])

        # Health check dalam
        health = run_health_check(svc)
        svc["response_time_ms"] = health["response_time_ms"]
        svc["health_message"] = health["health_message"]

        # Status up HANYA jika port LISTEN dan health check sehat.
        # Anti-flapping: "down" baru dicatat setelah beberapa kegagalan
        # beruntun, agar daemon yang lambat tidak tertera down-di-momen.
        _fail_streak = _svc_fail_streak.get(svc["port"], 0)
        if health["healthy"]:
            _svc_fail_streak[svc["port"]] = 0
            svc["status"] = "up"
        else:
            _svc_fail_streak[svc["port"]] = _fail_streak + 1
            svc["status"] = "down" if _fail_streak + 1 >= SERVICE_DOWN_AFTER_FAILS else "up"

        unique.append(svc)

    for stale in [p for p in _svc_fail_streak if p not in seen_ports]:
        del _svc_fail_streak[stale]
    for stale_k in [k for k in _HTTP_HEALTH_CACHE if k[0] not in seen_ports]:
        del _HTTP_HEALTH_CACHE[stale_k]

    return unique


# HTTP helpers
