#!/usr/bin/env python3
"""
Automated Project Rules & Quality Gate for Pantau Server.
Executed automatically by tools/sop_release.py before every release:
1. Zero hardcoded Indonesian words or non-standard NOC lexicon in Vue templates & en.js.
2. Zero '// ' code-comment prefixes or cartoon emojis in UI templates & en.js.
3. All table headers (<th>) use i18n t(...) or standard English bindings (no Indonesian).
4. Modal safety: no backdrop click-to-close on *Modal.vue and Esc support via useModalEsc.
5. Pagination rule: no always-show on NocTablePagination and no pagination in DashboardView.vue.
6. Agent purity: agent/agent_pantau.py imports Python standard library modules only.
"""

import ast
import os
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_SRC = ROOT_DIR / "frontend" / "src"
AGENT_FILE = ROOT_DIR / "agent" / "agent_pantau.py"
SERVER_DIR = ROOT_DIR / "server"

BACKEND_ID_RE = re.compile(
    r"\b(tidak|gagal|berhasil|silakan|dilarang|wajib|belum|sudah|harus|anda|pengguna|hak akses|kata sandi|masukkan|pilih|bukan|kosong)\b",
    re.IGNORECASE,
)

FORBIDDEN_ID_WORDS = [
    "Nama", "Ukuran", "Izin", "Pemilik", "Waktu", "Tindakan",
    "Aksi", "Pilih", "Batal", "Simpan", "Tutup", "Kembali",
    "Memuat", "Berkas",
]

FORBIDDEN_LEXICON_PATTERNS = [
    (r"\bMark Handled\b", "Use 'Acknowledge'"),
    (r"\bHANDLED\b", "Use 'ACKNOWLEDGED'"),
    (r"\bInvestigate\b", "Use 'Server Details' / 'Open Workspace'"),
    (r"\bTactical Workspace\b", "Use 'Asset Details' / 'Host Workspace'"),
    (r"\bActive SSH Intercepts\b", "Use 'Active SSH Sessions'"),
    (r"\bSever SSH\b", "Use 'Terminate SSH'"),
    (r"\bStorage Triage\b", "Use 'Storage Analysis'"),
    (r"\bHIGH INCIDENTS\b", "Use 'CRITICAL INCIDENTS'"),
    (r"\bNO SERVERS CONNECTED\b", "Use 'NO ASSETS CONNECTED'"),
    (r"Agent / Pkg", "Use 'Agent / Packages'"),
    (r"\bPerms\b", "Use 'Permissions'"),
    (r"\bArmada\b", "Use 'Assets'"),
    (r"\bfleet\b", "Use 'assets'"),
]

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")


def check_vue_file(file_path: Path) -> list[str]:
    errors = []
    content = file_path.read_text(encoding="utf-8")

    # Component size guardrail (Hard Rule: <250 lines per Vue component)
    total_lines = len(content.splitlines())
    if total_lines > 250:
        errors.append(
            f"[{file_path.name}] Exceeds 250-line component limit ({total_lines} lines) — extract subcomponents or composables"
        )

    # Pagination checks across full file
    if "always-show" in content or "alwaysShow" in content:
        if file_path.name != "NocTablePagination.vue":
            errors.append(f"[{file_path.name}] Forbidden alwaysShow prop on NocTablePagination")
    if file_path.name == "DashboardView.vue" and "NocTablePagination" in content:
        errors.append(f"[{file_path.name}] Pagination is strictly forbidden on DashboardView.vue")

    # Modal safety checks
    if file_path.name.endswith("Modal.vue") and file_path.name != "LoginModal.vue":
        if re.search(r'fixed\s+inset-0[^>]*@click(?:\.self)?=', content):
            errors.append(f"[{file_path.name}] Modal backdrop must NOT close on click (@click/@click.self on fixed inset-0)")
        if "useModalEsc" not in content and "'Escape'" not in content:
            errors.append(f"[{file_path.name}] Modal must bind Esc key via useModalEsc")

    m = re.search(r"<template>(.*?)</template>", content, re.DOTALL)
    if not m:
        return errors

    lines = m.group(1).splitlines()
    for line_idx, line in enumerate(lines, start=1):
        clean_line = line.strip()
        if clean_line.startswith("<!--") or clean_line.startswith("//"):
            continue

        # 1. Forbidden Indonesian words
        for word in FORBIDDEN_ID_WORDS:
            if re.search(rf"\b{re.escape(word)}\b", clean_line):
                if not ("data-i18n" in clean_line or "t(" in clean_line):
                    errors.append(
                        f"[{file_path.name}:{line_idx}] Hardcoded Indonesian word '{word}': {clean_line[:80]}"
                    )

        # 2. Forbidden non-standard lexicon (skip attribute/comment-only lines and {{ ... }} bindings)
        text_only = re.sub(r"<[^>]+>", " ", clean_line)
        text_no_expr = re.sub(r"\{\{[^}]+\}\}", " ", text_only)
        for pat, hint in FORBIDDEN_LEXICON_PATTERNS:
            if re.search(pat, text_no_expr, re.IGNORECASE):
                errors.append(
                    f"[{file_path.name}:{line_idx}] Non-standard term matching /{pat}/ ({hint}): {text_only.strip()[:80]}"
                )

        # 3. Forbidden '// ' prefix in UI text
        if re.search(r">\s*//\s+\S", clean_line) or clean_line.startswith("// "):
            errors.append(
                f"[{file_path.name}:{line_idx}] Forbidden '// ' prefix in UI text: {clean_line[:80]}"
            )

        # 4. Forbidden emojis in UI text
        if EMOJI_RE.search(text_only):
            errors.append(
                f"[{file_path.name}:{line_idx}] Forbidden emoji character in UI: {text_only.strip()[:80]}"
            )

        # 5. Raw <th> without t(...)
        th_match = re.search(r"<th\b[^>]*>([^<]+)</th>", clean_line)
        if th_match:
            raw_text = th_match.group(1).strip()
            if raw_text and not (raw_text.startswith("{{") and raw_text.endswith("}}")):
                errors.append(
                    f"[{file_path.name}:{line_idx}] Raw table header '{raw_text}' must use {{{{ t(...) }}}}: {clean_line[:80]}"
                )

        # 6. Disabled buttons must provide a title/:title explaining why
        if "<button" in clean_line and (":disabled=" in clean_line or re.search(r"\bdisabled\b", clean_line)):
            chunk = " ".join(lines[line_idx - 1 : line_idx + 4])
            if "title=" not in chunk and ":title=" not in chunk:
                errors.append(
                    f"[{file_path.name}:{line_idx}] Disabled button missing title/:title reason: {clean_line[:80]}"
                )

    return errors


def check_en_i18n() -> list[str]:
    errors = []
    en_file = FRONTEND_SRC / "i18n" / "en.js"
    if not en_file.exists():
        return errors
    for line_idx, line in enumerate(en_file.read_text(encoding="utf-8").splitlines(), start=1):
        clean_line = line.strip()
        if clean_line.startswith("//") or clean_line.startswith("/*"):
            continue
        for pat, hint in FORBIDDEN_LEXICON_PATTERNS:
            if re.search(pat, clean_line, re.IGNORECASE):
                errors.append(
                    f"[en.js:{line_idx}] Non-standard term matching /{pat}/ ({hint}): {clean_line[:80]}"
                )
        if EMOJI_RE.search(clean_line):
            errors.append(f"[en.js:{line_idx}] Forbidden emoji in en.js: {clean_line[:80]}")
    return errors


def check_agent_stdlib() -> list[str]:
    errors = []
    if not AGENT_FILE.exists():
        return errors
    tree = ast.parse(AGENT_FILE.read_text(encoding="utf-8"), filename=str(AGENT_FILE))
    stdlib = getattr(sys, "stdlib_module_names", set())
    if not stdlib:
        return errors
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in stdlib:
                    errors.append(f"[agent_pantau.py:{node.lineno}] Non-stdlib import '{top}'")
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            if top not in stdlib:
                errors.append(f"[agent_pantau.py:{node.lineno}] Non-stdlib import '{top}'")
    return errors


def check_docs_clean_slate() -> list[str]:
    errors = []
    for doc_name in ("README.md", "DEVELOPMENT.md"):
        doc_path = ROOT_DIR / doc_name
        if not doc_path.exists():
            continue
        for line_idx, line in enumerate(doc_path.read_text(encoding="utf-8").splitlines(), start=1):
            if re.search(r"rj45|aplikasi lama|sistem lama|app lama", line, re.IGNORECASE):
                errors.append(f"[{doc_name}:{line_idx}] Forbidden legacy-app comparison: {line.strip()[:80]}")
    return errors


def check_backend_api_english() -> list[str]:
    errors = []
    if not SERVER_DIR.exists():
        return errors
    for py_path in sorted(SERVER_DIR.rglob("*.py")):
        for line_idx, line in enumerate(py_path.read_text(encoding="utf-8").splitlines(), start=1):
            s = line.strip()
            if s.startswith("#"):
                continue
            if any(k in s for k in ("HTTPException", "detail=", '"message":', "'message':", '"error":', "'error':")):
                for m_str in re.findall(r"[\"']([^\"']+)[\"']", s):
                    if BACKEND_ID_RE.search(m_str):
                        errors.append(f"[{py_path.relative_to(ROOT_DIR)}:{line_idx}] Indonesian API message: {m_str[:80]}")
    return errors


def check_agent_err_exit_english() -> list[str]:
    errors = []
    if not AGENT_FILE.exists():
        return errors
    for line_idx, line in enumerate(AGENT_FILE.read_text(encoding="utf-8").splitlines(), start=1):
        s = line.strip()
        if "err_exit(" in s:
            for m_str in re.findall(r"[\"']([^\"']+)[\"']", s):
                if BACKEND_ID_RE.search(m_str):
                    errors.append(f"[agent_pantau.py:{line_idx}] Indonesian err_exit message: {m_str[:80]}")
    return errors


def main():
    print("[*] Running Automated Project Rules & Quality Gate...")
    all_errors = []

    for root, _, files in os.walk(FRONTEND_SRC):
        for f in files:
            if f.endswith(".vue"):
                all_errors.extend(check_vue_file(Path(root) / f))

    all_errors.extend(check_en_i18n())
    all_errors.extend(check_agent_stdlib())
    all_errors.extend(check_docs_clean_slate())
    all_errors.extend(check_backend_api_english())
    all_errors.extend(check_agent_err_exit_english())

    if all_errors:
        print(f"\n[ERROR] Found {len(all_errors)} project rule violations:")
        for err in all_errors:
            print(f"  -> {err}")
        sys.exit(1)
    else:
        print("[OK] All Vue templates, en.js, modals, pagination, and agent_pantau.py passed 100%!")
        sys.exit(0)


if __name__ == "__main__":
    main()
