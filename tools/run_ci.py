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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Pantau Server verification checks.")
    parser.add_argument("--with-db", action="store_true", help="Also run DB-backed control plane suite.")
    args = parser.parse_args()

    _run([PYTHON, "-m", "compileall", "-q", "server", "agent"])
    _run([PYTHON, "tools/test_time_utils.py"], {"PYTHONPATH": "server"})
    _run([PYTHON, "tools/test_auto_fix_engine.py"], {"PYTHONPATH": "server"})
    if args.with_db:
        _run([PYTHON, "tools/test_control_plane_suite.py"], {"PYTHONPATH": "server"})
    _run(["npm", "run", "build", "--prefix", "frontend"])
    print("[CI] All checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
