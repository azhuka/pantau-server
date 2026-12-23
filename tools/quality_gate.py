#!/usr/bin/env python3
"""Automated pre-release quality and regression gate for Pantau Server."""

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def check_static_hygiene() -> list[str]:
    """Scan server/, agent-go/, and frontend/src/ for forbidden lexicon, AI disclaimers, and non-English UI/API text."""
    errors: list[str] = []
    rx_lex = re.compile(r"\b(fleet|armada)\b", re.I)
    rx_ai = re.compile(r"\b(excluding|pantau-initiated|self-action|self-heal|best-effort|heuristic|workaround)\b", re.I)
    rx_id = re.compile(
        r"['\"`]([^'\"`]*\b(tidak ditemukan|silakan|sedang berjalan|kapasitas|tidak dapat|belum dikonfigurasi|insiden terbuka)\b[^'\"`]*)['\"`]",
        re.I,
    )

    for rel_root in ("server", "agent-go", "frontend/src"):
        root = ROOT_DIR / rel_root
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("__pycache__", "node_modules", "dist", "__tests__")]
            for fn in filenames:
                if not fn.endswith((".py", ".go", ".vue", ".js", ".ts")) or fn == "id.js":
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

    # Verify regressions fixed in v0.5.40-v0.5.42 stay fixed
    sas_src = (ROOT_DIR / "server" / "services" / "server_actions_service.py").read_text(encoding="utf-8")
    if "ServerExtras.server_id == server.id" in sas_src:
        errors.append("[TEST] server_actions_service.py must query by sid, not undefined server.id")

    if "DELETE FROM network_metrics WHERE timestamp" in ps_src:
        errors.append("[TEST] problem_service.py must delete network_metrics using recorded_at, not timestamp")
    if "existing_map[k] = new_prob" not in ps_src:
        errors.append("[TEST] problem_service.py must register newly inserted incidents in existing_map to avoid duplicates")

    fw_src = (ROOT_DIR / "agent-go" / "internal" / "security" / "cron_fw_ports_ssl.go").read_text(encoding="utf-8")
    if 'strings.Contains(strings.ToLower(string(out)), "active")' in fw_src:
        errors.append("[TEST] cron_fw_ports_ssl.go must not match 'inactive' via substring 'active'")

    esc_src = (ROOT_DIR / "frontend" / "src" / "utils" / "useModalEsc.ts").read_text(encoding="utf-8")
    if "() => true" in esc_src:
        errors.append("[TEST] useModalEsc.ts must honor boolean false instead of coercing to () => true")

    sel_src = (ROOT_DIR / "frontend" / "src" / "components" / "common" / "NocSelect.vue").read_text(encoding="utf-8")
    if "window.addEventListener('keydown', handleEscapeCapture, true)" not in sel_src:
        errors.append("[TEST] NocSelect.vue must listen on window capture phase so Escape closes dropdown before modal")

    wp_src = (ROOT_DIR / "frontend" / "src" / "utils" / "useWorkspaceProblems.js").read_text(encoding="utf-8")
    if "Array.isArray(src)" not in wp_src:
        errors.append("[TEST] useWorkspaceProblems.js getAttackerIps must handle array source_ips")

    # Verify regressions fixed in v0.5.44 stay fixed
    from services.audit_formatters import _format_audit_action_and_target
    _, ssh_desc = _format_audit_action_and_target("incident_detected", "ssh_active_session:root:pts_0:192.168.1.10", None)
    if ssh_desc != "root (pts/0 · 192.168.1.10)":
        errors.append(f"[TEST] _format_audit_action_and_target stripped paren: got {ssh_desc!r}")

    ws_src = (ROOT_DIR / "server" / "services" / "workspace_service.py").read_text(encoding="utf-8")
    if "func.max(SystemSnapshot.disks)" in ws_src or "func.max(SystemSnapshot.net)" in ws_src:
        errors.append("[TEST] workspace_service.py must not apply func.max() to JSON TEXT columns disks/net")

    ads_src = (ROOT_DIR / "server" / "services" / "agent_dispatch_service.py").read_text(encoding="utf-8")
    if "json.loads(raw_res)" not in ads_src or "isinstance(parsed_pkgs, list)" not in ads_src:
        errors.append("[TEST] agent_dispatch_service.py must validate PKG_LIST JSON as a list")
    if "LogRequest.unit == _SHELL_UNIT" not in ads_src:
        errors.append("[TEST] agent_dispatch_service.py must expire stale executing SHELL requests")

    oms_src = (ROOT_DIR / "server" / "services" / "operator_message_service.py").read_text(encoding="utf-8")
    if "OperatorMessage.asset_id.in_(allowed_sids)" not in oms_src:
        errors.append("[TEST] operator_message_service.py must push RBAC server filter down before LIMIT")

    slm_src = (ROOT_DIR / "frontend" / "src" / "utils" / "useServiceLogModal.js").read_text(encoding="utf-8")
    if "let pollGen = 0" not in slm_src or "setTimeout(r, 20)" in slm_src:
        errors.append("[TEST] useServiceLogModal.js must use monotonic pollGen instead of 20ms sleep race")

    fmo_src = (ROOT_DIR / "frontend" / "src" / "utils" / "useFileManagerOps.js").read_text(encoding="utf-8")
    if "const targets = [...selectedPaths.value]" not in fmo_src or "uploading.value)" not in fmo_src:
        errors.append("[TEST] useFileManagerOps.js must snapshot bulk delete targets and guard duplicate upload")

    rit_src = (ROOT_DIR / "frontend" / "src" / "components" / "incidents" / "ResolvedIncidentsTable.vue").read_text(encoding="utf-8")
    if "displayStats" not in rit_src:
        errors.append("[TEST] ResolvedIncidentsTable.vue must compute displayStats from filteredProblems")

    if "if (e.key === 'Tab')" not in sel_src or "!props.options[next]?.disabled" not in sel_src:
        errors.append("[TEST] NocSelect.vue must close on Tab and skip disabled options on arrow keys")

    rep_src = (ROOT_DIR / "server" / "services" / "report_service.py").read_text(encoding="utf-8")
    if "timedelta(hours=2)" not in rep_src:
        errors.append("[TEST] report_service.py must bound raw sys_snapshots fallback to 2h to prevent multi-minute scans")

    # Ensure zero native <select> elements remain and spline clamps control points
    native_selects = []
    for p in (ROOT_DIR / "frontend" / "src").rglob("*.vue"):
        if "<select" in p.read_text(encoding="utf-8"):
            native_selects.append(str(p.relative_to(ROOT_DIR)))
    if native_selects:
        errors.append(f"[TEST] Native <select> forbidden (use NocSelect.vue): {', '.join(native_selects)}")

    perf_src = (ROOT_DIR / "frontend" / "src" / "utils" / "usePerfCharts.js").read_text(encoding="utf-8")
    if "clampY(" not in perf_src:
        errors.append("[TEST] usePerfCharts.js buildSmoothSpline must clamp control points to [minY, maxY]")

    if "_backfill_hourly_disk_pct" not in ps_src:
        errors.append("[TEST] problem_service.py rollup_sys_snapshots_hourly must compute disk_max_pct")

    rpm_src = (ROOT_DIR / "frontend" / "src" / "components" / "common" / "ReportPreviewModal.vue").read_text(encoding="utf-8")
    if 'v-if="scope !== \'endpoints\'"' not in rpm_src:
        errors.append("[TEST] ReportPreviewModal.vue must guard server views with scope !== 'endpoints'")

    # Verify regressions fixed in v0.5.47 stay fixed
    tel_src = (ROOT_DIR / "server" / "services" / "telemetry_service.py").read_text(encoding="utf-8")
    if "not services_truncated" not in tel_src or "not paths_truncated" not in tel_src:
        errors.append("[TEST] telemetry_service.py must guard missing-item sweeps against truncated reports")
    if 'Command.status.in_(["success", "executed"])' not in tel_src:
        errors.append("[TEST] telemetry_service.py must require successful poweroff_host before enabling Proxmox HA")
    if "func.coalesce(Command.executed_at, Command.created_at) < stale_ota_cutoff" not in ads_src:
        errors.append("[TEST] agent_dispatch_service.py must measure executing OTA timeout from execution start")

    maint_src = (ROOT_DIR / "server" / "services" / "maintenance_service.py").read_text(encoding="utf-8")
    if "timedelta" in maint_src and "import datetime, timedelta" not in maint_src:
        errors.append("[TEST] maintenance_service.py uses timedelta and must import it from datetime")

    # Enforce title + aria-label on every icon-only button across all Vue components
    bare_buttons = []
    for p in sorted((ROOT_DIR / "frontend" / "src" / "components").rglob("*.vue")):
        txt = p.read_text(encoding="utf-8")
        for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", txt, re.S):
            attrs, body = m.group(1), m.group(2).strip()
            text_only = re.sub(r"<svg\b.*?</svg>", "", body, flags=re.S)
            text_only = re.sub(r"<[^>]+>", "", text_only).strip()
            if not text_only and "<svg" in body:
                has_title = bool(re.search(r"(?::title|title)=", attrs))
                has_aria = bool(re.search(r"(?::aria-label|aria-label)=", attrs))
                if not has_title or not has_aria:
                    ln = txt[: m.start()].count("\n") + 1
                    bare_buttons.append(f"{p.relative_to(ROOT_DIR)}:{ln}")
    if bare_buttons:
        errors.append(f"[TEST] Icon-only buttons missing title or aria-label: {', '.join(bare_buttons[:10])} (total {len(bare_buttons)})")

    from models.user import User
    scoped_empty = User(id=999, username="t", role="operator", is_active=1, allowed_server_ids="[]")
    if scoped_empty.get_allowed_server_ids() != []:
        errors.append("[TEST] User.get_allowed_server_ids() must fail closed to [] for empty list")
    scoped_bad = User(id=999, username="t", role="operator", is_active=1, allowed_server_ids="{bad-json")
    if scoped_bad.get_allowed_server_ids() != []:
        errors.append("[TEST] User.get_allowed_server_ids() must fail closed to [] for malformed JSON")

    # Verify full Go agent test suite, frontend typecheck, and frontend unit tests
    import subprocess
    res_go = subprocess.run(["go", "test", "-count=1", "./..."], cwd=ROOT_DIR / "agent-go", capture_output=True, text=True)
    if res_go.returncode != 0:
        errors.append(f"[TEST] Go agent tests failed: {res_go.stderr.strip() or res_go.stdout.strip()}")

    res_tsc = subprocess.run(["npm", "run", "typecheck", "--prefix", "frontend"], cwd=ROOT_DIR, capture_output=True, text=True)
    if res_tsc.returncode != 0:
        errors.append(f"[TEST] Frontend typecheck failed: {res_tsc.stdout.strip() or res_tsc.stderr.strip()}")

    res_vt = subprocess.run(["npm", "test", "--prefix", "frontend"], cwd=ROOT_DIR, capture_output=True, text=True)
    if res_vt.returncode != 0:
        errors.append(f"[TEST] Frontend unit tests failed: {res_vt.stdout.strip() or res_vt.stderr.strip()}")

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
