#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${1:-${ROOT_DIR}/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

LOCK_FILE="${BACKUP_DIR}/.backup_db.lock"
exec 9>"${LOCK_FILE}"
if ! flock -n 9; then
    echo "Backup already running (lock held: ${LOCK_FILE})" >&2
    exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/pantau_db_${STAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp"
trap 'rm -f "${TMP_FILE}"' EXIT

PYTHONPATH="${ROOT_DIR}/server" "${ROOT_DIR}/env/bin/python3" - <<'PY' | gzip -c > "${TMP_FILE}"
import subprocess
from urllib.parse import unquote, urlparse
from config import settings

u = urlparse(settings.database_url.replace("+pymysql", ""))
cmd = [
    "mysqldump",
    "--single-transaction",
    "--quick",
    "--routines",
    "--triggers",
    "-h", u.hostname or "127.0.0.1",
    "-P", str(u.port or 3306),
    "-u", unquote(u.username) if u.username else "root",
    u.path.lstrip("/"),
]
env = None
if u.password:
    import os
    env = dict(os.environ, MYSQL_PWD=unquote(u.password))
subprocess.run(cmd, env=env, check=True)
PY

if [[ ! -s "${TMP_FILE}" ]] || ! gzip -t "${TMP_FILE}"; then
    echo "Backup validation failed (empty or corrupt gzip): ${TMP_FILE}" >&2
    exit 1
fi
chmod 600 "${TMP_FILE}"
mv "${TMP_FILE}" "${OUT_FILE}"
find "${BACKUP_DIR}" -name "pantau_db_*.sql.gz" -type f -mtime "+${RETENTION_DAYS}" -delete
echo "Backup written: ${OUT_FILE}"
