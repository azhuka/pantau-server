#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT_DIR}/env/bin/python3"

echo "[1/5] Python syntax & bytecode compilation..."
"$PY" -m compileall -q "${ROOT_DIR}/server" "${ROOT_DIR}/agent" "${ROOT_DIR}/tools"

echo "[2/5] Quality & i18n rules gate..."
"$PY" "${ROOT_DIR}/tools/lint_i18n.py"

echo "[3/5] Frontend TypeScript typecheck..."
npm run typecheck --prefix "${ROOT_DIR}/frontend"

echo "[4/5] Frontend production Vite build..."
npm run build --prefix "${ROOT_DIR}/frontend"

echo "[5/5] Backend security & integration test suites..."
PYTHONPATH="${ROOT_DIR}/server" "$PY" "${ROOT_DIR}/tools/test_v0146_zero_knowledge_and_rbac.py"
PYTHONPATH="${ROOT_DIR}/server" "$PY" "${ROOT_DIR}/tools/test_2fa_login_security.py"
PYTHONPATH="${ROOT_DIR}/server" "$PY" "${ROOT_DIR}/tools/test_proxmox_ha_and_guardrails.py"
PYTHONPATH="${ROOT_DIR}/server" "$PY" "${ROOT_DIR}/tools/test_control_plane_suite.py"

echo "[OK] All CI quality gates passed 100%."
