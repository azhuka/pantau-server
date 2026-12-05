"""Domain service for host SSH connectivity testing and SSH public key provisioning."""

import logging
import os
import socket
import subprocess
from datetime import datetime
from core.time_utils import utcnow
from sqlalchemy.orm import Session
from models.misc import AuditLog
from models.server import Server

logger = logging.getLogger("pantau.provisioning")


def test_server_connection_payload(db: Session, sid: int) -> dict | None:
    """Test TCP port 22 SSH reachability and read the SSH banner if available."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None

    host = server.ip_address or server.hostname
    port = 22
    start_t = utcnow()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(3.0)
            res = sock.connect_ex((host, port))
            latency_ms = int((utcnow() - start_t).total_seconds() * 1000)
            if res == 0:
                banner = ""
                try:
                    banner = sock.recv(1024).decode("utf-8", errors="ignore").strip()
                except Exception:
                    logger.debug("SSH banner read failed; continuing without banner", exc_info=True)
                banner_info = f" ({banner})" if banner else ""
                return {
                    "ok": True,
                    "latency_ms": latency_ms,
                    "banner": banner,
                    "output": f"SSH Connected: {host}:{port} [{latency_ms}ms]{banner_info}",
                    "message": f"SSH connection to {host}:{port} succeeded [{latency_ms}ms]{banner_info}",
                }
            return {"ok": False, "error": f"Connection to {host}:{port} failed (TCP errno {res})"}
    except Exception as exc:
        return {"ok": False, "error": f"Failed to reach {host}:{port}: {str(exc)}"}


def inject_server_key_entry(db: Session, sid: int, username: str) -> dict | None:
    """Ensure a local NOC SSH key exists and provision it for local targets with audit logging."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None

    ssh_dir = os.path.expanduser("~/.ssh")
    os.makedirs(ssh_dir, exist_ok=True, mode=0o700)
    pub_key_path = os.path.join(ssh_dir, "id_ed25519.pub")
    priv_key_path = os.path.join(ssh_dir, "id_ed25519")
    if not os.path.exists(pub_key_path):
        pub_key_path_rsa = os.path.join(ssh_dir, "id_rsa.pub")
        if os.path.exists(pub_key_path_rsa):
            pub_key_path = pub_key_path_rsa
        else:
            subprocess.run(
                ["ssh-keygen", "-t", "ed25519", "-N", "", "-f", priv_key_path, "-C", "pantau-noc-key"],
                check=False,
                capture_output=True,
            )

    pub_key_content = ""
    if os.path.exists(pub_key_path):
        with open(pub_key_path, "r") as f:
            pub_key_content = f.read().strip()

    is_local = server.ip_address in ("127.0.0.1", "localhost", "::1")
    if not is_local:
        db.add(AuditLog(
            server_id=sid,
            username=username,
            action="inject_key",
            target=server.hostname,
            result="failed",
            created_at=utcnow(),
        ))
        db.commit()
        return {
            "ok": False,
            "error": f"Remote SSH key injection for {server.hostname} is not supported from the control plane; configure authorized_keys on the host directly.",
        }

    if pub_key_content:
        auth_keys_path = os.path.join(ssh_dir, "authorized_keys")
        existing_keys = ""
        if os.path.exists(auth_keys_path):
            with open(auth_keys_path, "r") as f:
                existing_keys = f.read()
        if pub_key_content not in existing_keys:
            with open(auth_keys_path, "a") as f:
                f.write(f"\n{pub_key_content}\n")

    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="inject_key",
        target=server.hostname,
        result="success",
        created_at=utcnow(),
    ))
    db.commit()

    return {
        "ok": True,
        "message": f"SSH public key provisioned for host {server.hostname}",
    }
