#!/usr/bin/env python3
"""Local CI runner for Pantau Server (syntax, DB-free unit tests, frontend build)."""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYTHON = sys.executable


def _run(cmd: list[str], extra_env: dict[str, str] | None = None) -> None:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    print(f"[CI] {' '.join(cmd)}")
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)


def _prepare_isolated_test_db() -> dict[str, str]:
    """Recreate pantau_schema_check cleanly from current models and seed baseline fixtures."""
    env = {"PYTHONPATH": "server", "DB_NAME": "pantau_schema_check"}
    bootstrap = (
        "import models.user, models.server, models.problem, models.misc; "
        "from core.database import Base, engine, SessionLocal; "
        "from core.schema_sync import ensure_schema_columns; "
        "from core.security import get_password_hash; "
        "from core.time_utils import utcnow; "
        "from models.user import User; "
        "from models.server import Server; "
        "assert engine.url.database == 'pantau_schema_check', f'Refusing to drop DB: {engine.url.database}'; "
        "Base.metadata.drop_all(bind=engine); "
        "Base.metadata.create_all(bind=engine); "
        "ensure_schema_columns(); "
        "db = SessionLocal(); "
        "db.add(User(username='master-admin', password_hash=get_password_hash('MasterTest@123'), role='master_admin', is_active=1)); "
        "db.add(Server(hostname='ci-test-node', ip_address='127.0.0.10', api_key='ci-test-key-0001', is_active=1, last_seen=utcnow())); "
        "db.commit(); db.close()"
    )
    _run([PYTHON, "-c", bootstrap], env)
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Pantau Server verification checks.")
    parser.add_argument("--with-db", action="store_true", help="Also run DB-backed control plane suite on isolated DB.")
    args = parser.parse_args()

    _run([PYTHON, "-m", "compileall", "-q", "server"])
    subprocess.run(["go", "vet", "./..."], cwd=os.path.join(ROOT, "agent-go"), check=True)
    subprocess.run(["go", "test", "-count=1", "./..."], cwd=os.path.join(ROOT, "agent-go"), check=True)
    _run([PYTHON, "tools/quality_gate.py"])
    _run([PYTHON, "tools/test_time_utils.py"], {"PYTHONPATH": "server"})
    _run([PYTHON, "tools/test_auto_fix_engine.py"], {"PYTHONPATH": "server"})
    _run([PYTHON, "-m", "unittest", "tools/test_ai_advisor.py", "tools/test_ota_dispatch.py", "tools/test_control_ws_transport.py", "-v"], {"PYTHONPATH": "server"})
    if args.with_db:
        test_env = _prepare_isolated_test_db()
        _run([PYTHON, "-m", "unittest", "tools/test_control_plane_suite.py", "tools/test_proxmox_ha_and_guardrails.py", "tools/test_v0146_zero_knowledge_and_rbac.py", "tools/test_incident_intelligence.py", "-v"], test_env)
    _run(["npm", "run", "typecheck", "--prefix", "frontend"])
    _run(["npm", "run", "test", "--prefix", "frontend"])
    _run(["npm", "run", "build", "--prefix", "frontend"])
    print("[CI] All checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
