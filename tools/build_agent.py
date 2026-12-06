#!/usr/bin/env python3
"""Assemble agent/agent_pantau.py deterministically from agent/src/*.py modules."""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "agent" / "src"
OUT_FILE = ROOT_DIR / "agent" / "agent_pantau.py"


def build_source() -> str:
    parts = sorted(SRC_DIR.glob("[0-9][0-9]_*.py"))
    if not parts:
        raise FileNotFoundError(f"No agent source modules found in {SRC_DIR}")
    return "".join(p.read_text(encoding="utf-8") for p in parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or verify agent/agent_pantau.py from agent/src modules.")
    parser.add_argument("--check", action="store_true", help="Verify agent/agent_pantau.py matches agent/src/*.py.")
    args = parser.parse_args()

    assembled = build_source()
    if args.check:
        current = OUT_FILE.read_text(encoding="utf-8") if OUT_FILE.exists() else ""
        if current != assembled:
            print("[ERR] agent/agent_pantau.py is out of sync with agent/src/*.py. Run tools/build_agent.py.", file=sys.stderr)
            return 1
        print("[OK] agent/agent_pantau.py is in sync with agent/src/*.py.")
        return 0

    OUT_FILE.write_text(assembled, encoding="utf-8")
    print(f"[OK] Built {OUT_FILE} ({len(assembled.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
