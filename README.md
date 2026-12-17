# Pantau Server

[![Version](https://img.shields.io/badge/version-v0.4.39-blue.svg)](file:///home/bos/pantau-server/server/config.py)
[![Backend](https://img.shields.io/badge/backend-FastAPI%20%7C%20Python%203.12-emerald.svg)](file:///home/bos/pantau-server/server/main.py)
[![Frontend](https://img.shields.io/badge/frontend-Vue%203%20%7C%20Tailwind%20CSS-cyan.svg)](file:///home/bos/pantau-server/frontend/src/App.vue)
[![Database](https://img.shields.io/badge/database-MySQL%208.0%2B%20%7C%20MariaDB-orange.svg)](file:///home/bos/pantau-server/server/models/)
[![License](https://img.shields.io/badge/license-Proprietary-darkred.svg)](#license)

Pantau Server is a self-hosted Linux infrastructure monitoring and operations control plane designed for Network Operations Centers (NOC) and system administrators. It delivers real-time kernel-level telemetry, synthetic endpoint probing, centralized incident triaging with controlled self-healing, and live host operations across multi-node environments.

---

## Key Capabilities

* **Passive Macro Dashboard:** 24/7 situational awareness with KPI cards, active incident summary, and Table/Grid asset views (including linked endpoint status) with zero pagination on the main screen.
* **Synthetic Endpoints & Network Probing:** Monitor HTTP/HTTPS, ICMP Ping, and TCP Port targets with immediate connection validation on save, interactive SVG latency charts, 24h/30d uptime tracking, and 3-tier environment severity mapping (`Production (Crucial)`, `Production (Standard)`, `Non-Production`).
* **Smart Incident Triage & Controlled Auto-Heal:**
  - **4-Level Severity Taxonomy:** `Danger` (Red), `Critical` (Orange), `Warning` (Yellow), and `Info` (Blue).
  - **Agent vs Host Reachability Probe:** Automatically tests TCP/22 and ICMP Ping when a host heartbeat stops to distinguish `Agent down (Host Reachable)` from `HOST OFFLINE`.
  - **Automatic Root-Cause Extraction:** Captures `journalctl` error excerpts for failed services and correlates linked endpoint failures with host service outages.
  - **Opt-In Service Auto-Heal:** Bounded auto-restart (max 2 attempts per 15 minutes) for non-database services with strict guardrails (skipped during Maintenance Mode, intentional operator `stop`, or OOM events).
* **Automatic Read-Only AI Analysis:** Supports Gemini, OpenAI-Compatible, and Ollama with encrypted API keys and secret redaction. Automatically analyzes new incidents in the background and keeps per-host Health Summaries and cross-asset Briefings updated (60s debounced on state changes) as default operator views with rule-based fallbacks.
* **Asset Details Workspace:** Floating inspection modal (`Esc` to close) covering:
  - **Overview & Performance:** Real-time CPU, RAM, Swap, Disk I/O, Load Average, and hardware specs.
  - **System Services & Processes:** Audit `systemd` units, inspect logs, start/stop/restart services, and manage running processes.
  - **Network, Firewall & Cron:** Inspect listening sockets, UFW firewall rules, crontabs, and systemd timers.
  - **Users, SSH & Packages:** Monitor active SSH sessions with instant termination, local user accounts, and OS package updates (`apt update` / `apt upgrade`).
  - **Proxmox HA Protection:** Prevents remote Power Off on Proxmox HA-protected nodes.
* **Global Web Terminal & File Manager:** Multi-tab PTY terminal (`xterm.js`) with bottom-shelf keep-alive and remote file browser/editor.
* **Granular RBAC, 2FA & Audit Log:** 3-role hierarchy (`master_admin`, `operator` with 16 granular permissions & per-server scope isolation, `viewer`), TOTP 2FA, and full chronological Audit Log.

---

## Architecture & Technology Stack

* **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 ORM, Uvicorn ASGI server.
* **Frontend:** Vue 3 (Composition API), Vite 8, Tailwind CSS v4, `xterm.js`.
* **Database:** MySQL 8.0+ / MariaDB 10.6+ InnoDB with normalized relational schemas.
* **Client Agent:** Standalone Python daemon (`agent/agent_pantau.py`) using Python 3.10+ standard library only (zero external dependencies).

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

---

## Keyboard Navigation

* `1`: Navigate to Dashboard
* `2`: Navigate to Incidents
* `3`: Navigate to Assets
* `4`: Navigate to Audit Log
* `5`: Navigate to Settings
* `[`: Switch to previous host in Asset Details
* `]`: Switch to next host in Asset Details
* `ESC`: Close topmost active modal

---

## License

Copyright © 2026 Pantau Server Project (azhuka). All rights reserved.
