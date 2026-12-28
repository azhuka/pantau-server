# Pantau Server

[![Version](https://img.shields.io/badge/version-v0.5.100-blue.svg)](file:///home/bos/pantau-server/server/config.py)
[![Backend](https://img.shields.io/badge/backend-FastAPI%20%7C%20Python%203.12-emerald.svg)](file:///home/bos/pantau-server/server/main.py)
[![Frontend](https://img.shields.io/badge/frontend-Vue%203%20%7C%20Tailwind%20CSS-cyan.svg)](file:///home/bos/pantau-server/frontend/src/App.vue)
[![Database](https://img.shields.io/badge/database-MySQL%208.0%2B%20%7C%20MariaDB-orange.svg)](file:///home/bos/pantau-server/server/models/)
[![License](https://img.shields.io/badge/license-Proprietary-darkred.svg)](#license)

Pantau Server is a self-hosted Linux infrastructure monitoring and operations control plane designed for Network Operations Centers (NOC) and system administrators. It delivers real-time kernel-level telemetry, synthetic endpoint probing, centralized incident triaging with controlled self-healing, and live host operations across multi-node environments.

---

## Key Capabilities

* **Passive Macro Dashboard:** 24/7 situational awareness with 3-card KPI summary, active incident summary, and Table/Grid asset views (including linked endpoint status) with zero pagination on the main screen.
* **Smart Incident Triage & Controlled Auto-Heal:**
  - **4-Level Severity Taxonomy:** `Danger` (Red), `Critical` (Orange), `Warning` (Yellow), and `Info` (Blue).
  - **Agent vs Host Reachability Probe:** Automatically tests TCP/22 and ICMP Ping when a host heartbeat stops to distinguish `Agent down (Host Reachable)` from `HOST OFFLINE`.
  - **Automatic Root-Cause Extraction:** Captures `journalctl` error excerpts for failed services and correlates linked endpoint failures with host service outages.
  - **Opt-In Service Auto-Heal:** Bounded auto-restart (max 2 attempts per 15 minutes) for non-database services with strict guardrails (skipped during Maintenance Mode, intentional operator `stop`, or OOM events).
* **Granular RBAC, 2FA & Audit Log:** 3-role hierarchy (`master_admin`, `operator` with 16 granular permissions & per-server scope isolation, `viewer`), TOTP 2FA, Step-up Lease re-authentication, and full chronological Audit Log.

---

## Operator Tools

Specific tools available to operators for deep monitoring, host investigation, remote intervention, network probing, and incident analysis:

* **Host Investigation & Diagnostics (`Host Workspace` / `Server Details`):**
  - **Performance:** Real-time CPU, RAM, Swap, Disk I/O, Load Average, and hardware specs.
  - **Host Incidents:** Per-host active and resolved incidents with `Acknowledge`, `Ignore`, and `Terminate SSH Session` actions.
  - **Services & Listening Ports:** Audit and control `systemd` units (`start`, `stop`, `restart`, `reload`, `enable`, `disable`), inspect service logs, and view listening ports and active network connections.
  - **Process Manager:** Inspect running processes (PID, CPU, RAM) and send process signals (`SIGTERM`, `SIGKILL`, `SIGSTOP`, `SIGCONT`).
  - **Firewall Rules & Cron Jobs:** Manage UFW rules (ports and IP blocks), crontabs, and systemd timers.
  - **Users & Active SSH Sessions:** Audit local Linux accounts, groups, user activity history, and terminate active SSH sessions.
  - **FIM & SSL/TLS Monitor:** SHA-256 File Integrity Monitoring on critical Linux paths and local SSL/TLS certificate expiration tracking.
  - **OS Packages (APT) & System Logs:** Inspect installed/upgradable packages, run `Update OS` / `Upgrade OS`, and inspect system logs.
  - **Storage Analysis & Server Full Report:** Disk usage/directory triage and complete technical host report view.
* **Interactive Remote Access & Intervention:**
  - **Web Terminal:** Multi-tab PTY `/bin/bash` terminal (`xterm.js`) with Step-up Lease + 2FA protection and bottom-shelf keep-alive.
  - **Remote File Manager:** Remote file browser, upload/download, and text editor protected by Step-up Lease + 2FA.
  - **Maintenance Mode & Host Power Control:** Alert suppression windows during maintenance, `Reboot`, and `Power OFF` (blocked on Proxmox HA-protected nodes).
* **Network & Synthetic Probing Tools:**
  - **Endpoint & Network Probing:** HTTP/HTTPS, ICMP Ping, and TCP Port synthetic monitoring with immediate validation on save, SVG latency charts, and 24h/30d uptime tracking.
  - **Network Device SNMP Monitor:** Passive SNMP (`v2c` / `v3`) monitoring for routers, switches, and gateways (CPU, memory, WAN interfaces, ISP gateway ping).
* **Intelligence & Mitigation Tools:**
  - **AI Advisor (Read-Only):** LLM-assisted root-cause analysis for incidents and service logs (Gemini, OpenAI-Compatible, Ollama) with encrypted API keys and secret redaction.
  - **Smart Auto-Fix & Early Warnings:** Rule-based deterministic remediation (`service_down`, `failed_logins`, `disk_usage`, `agent_outdated`) and early risk detection before full incidents trigger.

---

## Architecture & Technology Stack

* **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 ORM, Uvicorn ASGI server.
* **Frontend:** Vue 3 (Composition API), Vite 8, Tailwind CSS v4, `xterm.js`.
* **Database:** MySQL 8.0+ / MariaDB 10.6+ InnoDB with normalized relational schemas.
* **Client Agent:** Go static binary (`agent-go/`, zero runtime dependencies, one-line installer `GET /install`, binary OTA via `/api/agent/binary`).

---

## Prerequisites

* **Operating System:** Linux (Ubuntu 22.04 / 24.04 LTS, Debian 12, RHEL / Rocky Linux 9).
* **Python:** 3.10 or higher.
* **Database:** MySQL 8.0+ or MariaDB 10.6+ (InnoDB storage engine).
* **Node.js:** 18 LTS or higher (for building frontend assets).

---

## Production Installation

Run on the central monitoring server (Ubuntu 22.04/24.04 LTS or Debian 12):

```bash
# 1. Install system prerequisites
sudo apt update && sudo apt install -y python3 python3-venv python3-pip mariadb-server git curl rsync openssl

# 2. Clone repository
git clone https://github.com/azhuka/pantau-server.git
cd pantau-server

# 3. Run production installer
sudo bash install-server.sh
```

The installer automatically:
- Creates the dedicated `pantau-server` system user and installs backend files to `/opt/pantau/server/` and compiled SPA assets to `/opt/pantau/frontend/dist/`.
- Creates `/opt/pantau/server/env` and installs dependencies from `server/requirements.txt`.
- Initializes MariaDB database `pantau_db` and user `pantau_dash`, and writes `/opt/pantau/server/.env` (mode `640`).
- Installs, enables, and starts `pantau-server.service` on port `8400`.
- Creates the initial `master_admin` account via `seed_admin.py` (skipped if a `master_admin` already exists).

Access the control console at `http://<SERVER_IP>:8400`.

---

## Client Agent Installation (`pantau-agent`)

Register the target Linux host in the Pantau Server web console (`Assets` → `Add Host`) to obtain its `API_KEY`, then run the one-line installer on the client host (`x86_64`/`amd64` or `arm64`/`aarch64` with `systemd`):

```bash
curl -fsSL http://<SERVER_IP>:8400/install | sudo bash -s -- --key <API_KEY>
```

**Installer Options & Behavior:**
- `--key <API_KEY>` (`-k`): Host API key from Pantau Server. If omitted on an already-configured host, the installer reuses the existing key from `agent_pantau.service` or `/etc/pantau/config.json`. If the key is missing or rejected (`401`), an interactive prompt (`/dev/tty`) is shown.
- `--url <SERVER_URL>` (`-u`): Override the Pantau Server URL (defaults to the URL used to fetch `/install`).
- Automatically downloads the static Go binary (`/opt/pantau/agent/pantau-agent`), verifies its SHA-256 checksum via `/api/agent/binary/sha256`, configures `pantau` non-root user + `/etc/sudoers.d/pantau-agent` + `/usr/local/sbin/pantau-*` wrappers, and enables `agent_pantau.service`.
- Subsequent agent updates are delivered automatically over-the-air (OTA) from `/api/agent/binary`.

---

## Development Setup

### 1. Backend
```bash
python3 -m venv env
source env/bin/activate
pip install --upgrade pip
pip install -r server/requirements.txt
cp server/.env.example server/.env
uvicorn main:app --app-dir server --host 0.0.0.0 --port 8400 --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run build
```

### 3. Client Agent (Go)
```bash
cd agent-go
go test ./...
CGO_ENABLED=0 go build -ldflags="-s -w" -o pantau-agent ./cmd/pantau-agent
```

---

## Keyboard Navigation

* `1`: Navigate to Dashboard
* `2`: Navigate to Incidents
* `3`: Navigate to Assets
* `4`: Navigate to Audit Log
* `5`: Navigate to Settings
* `[`: Switch to previous host in Server Details (`Host Workspace`)
* `]`: Switch to next host in Server Details (`Host Workspace`)
* `ESC`: Close topmost active modal

---

## License

Copyright © 2026 Pantau Server Project (azhuka). All rights reserved.
