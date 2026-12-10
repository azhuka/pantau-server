#!/usr/bin/env python3
"""Automated pre-release quality and regression gate for Pantau Server."""

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def check_static_hygiene() -> list[str]:
    """Scan server/, agent/src/, and frontend/src/ for forbidden lexicon, AI disclaimers, and non-English UI/API text."""
    errors: list[str] = []
    rx_lex = re.compile(r"\b(fleet|armada)\b", re.I)
    rx_ai = re.compile(r"\b(excluding|pantau-initiated|self-action|self-heal|best-effort|heuristic|workaround)\b", re.I)
    rx_id = re.compile(
        r"['\"`]([^'\"`]*\b(tidak ditemukan|silakan|sedang berjalan|kapasitas|tidak dapat|belum dikonfigurasi|insiden terbuka)\b[^'\"`]*)['\"`]",
        re.I,
    )

    for rel_root in ("server", "agent/src", "frontend/src"):
        root = ROOT_DIR / rel_root
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("__pycache__", "node_modules", "dist", "__tests__")]
            for fn in filenames:
                if not fn.endswith((".py", ".vue", ".js", ".ts")) or fn == "id.js":
                    continue
                path = Path(dirpath) / fn
                rel_path = path.relative_to(ROOT_DIR)
                for idx, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    s = line.strip()
                    if not s or s.startswith(("#", "//", "/*", "*", "<!--", '"""', "'''")):
                        continue
                    if rx_lex.search(s):
                        errors.append(f"[LEXICON] {rel_path}:{idx}: {s[:140]}")
                    if rx_ai.search(s) and "print(" not in s and "_log_debug(" not in s and "logger." not in s:
                        errors.append(f"[AI_PHRASE] {rel_path}:{idx}: {s[:140]}")
                    if rx_id.search(s) and "print(" not in s and "_log_debug(" not in s and "logger." not in s and ".replace(" not in s:
                        errors.append(f"[NON_EN_UI] {rel_path}:{idx}: {s[:140]}")
    return errors


def check_behavioral_regressions() -> list[str]:
    """Run fast behavioral assertions against core server and agent modules."""
    errors: list[str] = []
    sys.path.insert(0, str(ROOT_DIR / "server"))

    from services.audit_formatters import _normalize_status
    from services.problem_query_service import _classify_component

    if _normalize_status("detected", None, "incident_detected") != "DETECTED":
        errors.append("[TEST] _normalize_status('detected', None, 'incident_detected') must return 'DETECTED'")
    if _normalize_status("resolved", None, "incident_resolved") != "RESOLVED":
        errors.append("[TEST] _normalize_status('resolved', None, 'incident_resolved') must return 'RESOLVED'")
    if _normalize_status("success", None, "restart_service") != "SUCCESS":
        errors.append("[TEST] _normalize_status('success', None, 'restart_service') must return 'SUCCESS'")

    if _classify_component("probe_failed:10") != "Endpoint":
        errors.append("[TEST] _classify_component('probe_failed:10') must return 'Endpoint'")
    if _classify_component("nd_gateway_down") != "Network":
        errors.append("[TEST] _classify_component('nd_gateway_down') must return 'Network'")
    if _classify_component("agent_stale") != "Connectivity":
        errors.append("[TEST] _classify_component('agent_stale') must return 'Connectivity'")

    ps_src = (ROOT_DIR / "server" / "services" / "problem_service.py").read_text(encoding="utf-8")
    if 'action="incident_detected"' in ps_src or 'action="incident_resolved"' in ps_src:
        errors.append("[TEST] problem_service.py must not write incident_detected/incident_resolved to AuditLog")

    inc_view_src = (ROOT_DIR / "frontend" / "src" / "components" / "incidents" / "IncidentView.vue").read_text(encoding="utf-8")
    if '@dismiss-risk="handleDismissRisk"' in inc_view_src and "handleDismissRisk," not in inc_view_src:
        errors.append("[TEST] IncidentView.vue binds @dismiss-risk='handleDismissRisk' but does not destructure handleDismissRisk")
    use_inc_src = (ROOT_DIR / "frontend" / "src" / "utils" / "useIncidentView.js").read_text(encoding="utf-8")
    if "network_device_id" not in use_inc_src:
        errors.append("[TEST] useIncidentView.js must handle network_device_id in handleOpenWorkspace")

    # Verify agent FIM directory exclusion logic on a real temp directory
    fim_src = (ROOT_DIR / "agent" / "src" / "05_security_fim_logs.py").read_text(encoding="utf-8")
    ns: dict = {
        "os": os, "stat": __import__("stat"), "hashlib": __import__("hashlib"),
        "pwd": __import__("pwd"), "grp": __import__("grp"),
        "_is_volatile_fim_file": lambda r, f: False,
        "run_file_op": lambda *a, **kw: {"ok": False},
    }
    start = fim_src.index("def _normalize_fim_excludes(")
    end = fim_src.index("def _inspect_fim_target(")
    exec(fim_src[start:end], ns)

    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "wp-config.php").write_text("<?php // cfg", encoding="utf-8")
        (Path(tmp) / "debug.log").write_text("log line", encoding="utf-8")
        wp_content = Path(tmp) / "wp-content"
        wp_content.mkdir()
        (wp_content / "object-cache.php").write_text("<?php // cache", encoding="utf-8")
        cache_dir = wp_content / "cache"
        cache_dir.mkdir()
        (cache_dir / "page.html").write_text("cached", encoding="utf-8")

        res = ns["_scan_dir_tree"](tmp, excludes=["wp-content/cache", "wp-content/object-cache.php", "*.log"])
        files_found = set(res["files"].keys())
        if files_found != {"wp-config.php"}:
            errors.append(f"[TEST] FIM exclusions failed: expected {{'wp-config.php'}}, got {files_found}")

    return errors


def main() -> int:
    errs = check_static_hygiene() + check_behavioral_regressions()
    if errs:
        print("[QUALITY GATE FAILED]")
        for e in errs:
            print(" ", e)
        return 1
    print("[QUALITY GATE PASSED] Static hygiene & behavioral regression tests: 100% OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
