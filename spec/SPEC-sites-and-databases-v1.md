# Spec: Sites & Database Management — V1

## Assumptions
1. **Execution Path:** All site discovery, web server config inspection/validation (`nginx -t`, `apache2ctl -t`, OpenLiteSpeed config test), and database queries/operations execute locally on the target host via `pantau-agent` (`agent/agent_pantau.py`), never by opening public database ports or connecting directly from the browser.
2. **Agent Zero-Dependency Constraint:** `agent/agent_pantau.py` uses Python 3.10+ standard library only (no `pymysql` or external pip packages); MySQL/MariaDB operations are executed via the host's installed CLI clients (`mysql`/`mariadb`, `mysqldump`/`mariadb-dump`) invoked safely via `subprocess` with temporary defaults-file/env credentials (never passing passwords on CLI argv).
3. **Database Engine Scope (V1):** V1 implements **MySQL/MariaDB** (majority stack) behind a clean adapter interface so **PostgreSQL** can be added in V2 without rewriting the UI or API contract.
4. **Web Server Scope (V1):** Auto-detection, vhost editing, and `Test Config` support **Nginx** (including reverse proxy), **Apache2** (`apache2`/`httpd`), and **OpenLiteSpeed** (`lsws`/`lshttpd`/`openlitespeed`).
5. **UI Language & Conventions:** All UI labels, API responses, and error messages strictly follow standard NOC English (`GEMINI.md` & `AGENTS.md`). Every modal supports Full Window, Pop-out to New Browser Tab, and Esc/Close-button-only dismissal.

---

## 1. Objective
Add a **`Sites`** management tab inside **Asset Details** (`ServerWorkspaceModal.vue`) and a **`Test Config`** action on web server units in the **Services** tab:
- **Asset Details -> `Sites` Tab:** Launches/embeds the Sites management view with a **Sites Manager Modal** (`SitesManagerModal.vue`) supporting standard modal, **Full Window**, and **Open in New Browser Tab** (pop-out), containing 3 sub-tabs:
  1. **`List`:** Table of auto-detected and manually added/corrected deployed sites with 5 columns:
     - `App Name`
     - `Site URL`
     - `Web Server` (Nginx, Apache2, OpenLiteSpeed, Nginx Reverse Proxy)
     - `Directory Path` (clickable to open `RemoteFileManagerModal` directly at that directory)
     - `Actions` (`Actions ▾` dropdown: `Open Site` in new tab, `File Manager`, `Edit` modal for name/URL/path/web server, `Delete`)
  2. **`Vhost`:** Global web server configuration editor for the selected site/vhost file, with `Save`, `Test Config`, and `Reload` / `Restart` web server service buttons. Validation runs via the target host's real web server syntax check so invalid or incompatible configs are rejected before reload.
  3. **`Database`:** HeidiSQL-style local-via-agent database manager (connection profile selector, left object tree of databases & tables, table structure/data browser, SQL query runner, SQL export/import, and DB user/privilege management).
- **Asset Details -> `Services` Tab Enhancement:** Add `Test Config` to `WorkspaceServiceActionMenu.vue` exclusively for web server systemd units (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`), executing the corresponding syntax check and displaying full output.
- **Granular RBAC:** Add `can_manage_sites` and `can_manage_databases` to `OPERATOR_PERMISSIONS` (`server/security_auth.py`) so website/database operators can be granted scoped permissions; Viewers remain strictly read-only.

---

## 2. Tech Stack
- **Backend:** Python 3.10+, FastAPI, SQLAlchemy (InnoDB MySQL `pantau_db`), Pydantic v2.
- **Frontend:** Vue 3.5 (`<script setup>`), Vite 8, Tailwind CSS v4, SVG icons (no emojis).
- **Agent:** `agent/agent_pantau.py` (Python 3.10+ standard library only).

---

## 3. Commands
- **Backend syntax check:** `/home/bos/pantau-server/env/bin/python3 -m compileall -q /home/bos/pantau-server/server /home/bos/pantau-server/agent`
- **Frontend production build:** `npm run build --prefix /home/bos/pantau-server/frontend`
- **Backend dev server:** `source /home/bos/pantau-server/env/bin/activate && uvicorn main:app --app-dir /home/bos/pantau-server/server --host 0.0.0.0 --port 8401`
- **Release automation:** `/home/bos/pantau-server/env/bin/python3 /home/bos/pantau-server/tools/sop_release.py --patch --commit-msg "..." --title "..."`

---

## 4. Project Structure
```
server/
  models/site_db.py          # SQLAlchemy models: ServerSite, ServerDbProfile
  schemas/site_db.py         # Pydantic request/response schemas
  services/site_db_service.py# Business logic, credential encryption, audit logging
  routers/sites.py           # HTTP endpoints for Sites, Vhost Config, Test Config
  routers/databases.py       # HTTP endpoints for DB profiles & HeidiSQL operations
  security_auth.py           # Add can_manage_sites & can_manage_databases permissions
agent/
  agent_pantau.py            # Auto-detect vhosts, test_webserver_config, db_exec handlers
frontend/src/
  components/workspace/
    SitesManagerModal.vue    # Modal with Full Window, Popout Tab, and 3 sub-tabs (List, Vhost, Database)
    tabs/
      WorkspaceSitesTab.vue  # Asset Details "Sites" tab + launch SitesManagerModal
      SitesListPane.vue      # 5-column List table + Actions dropdown + Add/Edit modal
      WebServerConfigPane.vue# Vhost config editor + Save + Test Config + Reload/Restart
      DbHeidiPane.vue        # HeidiSQL-style DB tree, data/structure, SQL runner
      WorkspaceServiceActionMenu.vue # Conditional "Test Config" for web server units
```

---

## 5. Code Style & Conventions
- Backend `routers/` handle HTTP transport, Pydantic validation, RBAC checks, and DB session lifecycle only; domain logic lives in `services/`.
- SQLAlchemy queries use explicit eager loading or serialize within the active session; multi-step writes are atomic.
- Frontend `.vue` components stay `<250` lines each; split into focused sub-components.
- Table action uniformity: `Actions ▾` dropdown (`z-index: 9999`) for the 4-action `List` table; Viewers see read-only view icon (`26x26px`) or disabled mutations. Pagination (`NocTablePagination`) auto-hides when `<= 10` rows.
- Disabled buttons use `opacity: 0.38`, `cursor: not-allowed`, blocked click, and specific `title="..."` reason.

Example backend permission guard pattern (`server/routers/sites.py`):
```python
def _require_site_manage(user: User) -> None:
    if not (user.is_master_admin or user.has_perm("can_manage_sites")):
        raise HTTPException(status_code=403, detail="Permission 'can_manage_sites' is required")
```

---

## 6. Testing Strategy
- **Syntax & Build Gate:** `compileall -q` on `server/` and `agent/` + `npm run build` on `frontend/` must pass 100% after every slice.
- **Backend Unit/API Tests:** Automated Python tests covering:
  - RBAC enforcement (Viewer read-only 403 on mutations; scoped Operator with/without `can_manage_sites` and `can_manage_databases`).
  - Manual site CRUD & override preservation when auto-detection updates.
  - Web server `test_config` command mapping (`nginx`, `apache2`/`httpd`, `openlitespeed`/`lsws`) and rejection of arbitrary unit names.
  - Credential encryption/decryption round-trip for `ServerDbProfile` (never returning plaintext passwords in API responses).
- **UI Verification:** Inspect rendered views using Moli (`moli-webfetch` / `moli-cdp-server`) for modal layout, Full Window, Pop-out tab, File Manager deep-link, and zero console errors.
- **Fleet Field Verification:** After release via `sop-pantau`, verify 100% of active agents report on the new version in `pantau_db`.

---

## 7. Boundaries
- **Always:**
  - Execute all OS/DB commands exclusively via `pantau-agent` with strict allowlists and never expose DB ports publicly.
  - Encrypt stored DB profile passwords at rest using the server's secret key; never return DB passwords in API responses or logs.
  - Log every mutating site, vhost config, and database action to the Audit Trail.
  - Keep `agent/agent_pantau.py` 100% Python stdlib-only.
- **Ask first:**
  - Adding any new Python/npm package dependency.
  - Dropping or altering existing `pantau_db` tables.
  - Executing destructive DB actions in production tests.
- **Never:**
  - Touch or modify any file or process in `/home/bos/rj45`.
  - Pass database passwords on shell CLI arguments (`ps aux` exposure); always use temporary defaults-file with `0600` permissions cleaned up in `finally`.
  - Fabricate dummy/placeholder sites, vhosts, or database rows.
  - Duplicate Cron, SSL/TLS, Firewall, Ports, or Logs management inside the Sites modal.

---

## 8. Success Criteria
1. Opening Asset Details shows the `Sites` tab; auto-detected Nginx/Apache2/OpenLiteSpeed sites appear in the `List` sub-tab with `App Name`, `Site URL`, `Web Server`, clickable `Directory Path`, and `Actions ▾`.
2. Clicking `Directory Path` or `Actions -> File Manager` opens `RemoteFileManagerModal` directly at that site's directory.
3. Operators with `can_manage_sites` can manually add, edit (name, URL, web server, path), or delete site entries without auto-detection overwriting manual overrides.
4. Opening `SitesManagerModal` supports modal view, Full Window toggle, and Pop-out to a new browser tab; it does not close on backdrop click.
5. In `Vhost` sub-tab, users can edit a vhost config file, click `Save`, `Test Config` (seeing real `nginx -t` / `apache2ctl -t` / OLS test output), and `Reload` / `Restart` the web server service; invalid configs are rejected by `Test Config`.
6. In Asset Details -> `Services` tab, web server units (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`) display `Test Config` in their `Actions ▾` menu and return real syntax-check output; non-web-server units do not show `Test Config`.
7. In `Database` sub-tab (HeidiSQL-style), Operators with `can_manage_databases` can configure a local DB profile (via agent), browse databases/tables/columns, view/filter rows, run SQL queries, export/import SQL dumps, and manage DB users/privileges.
8. Viewers can view Sites, Vhost configs, and DB schemas/read-only metadata only, and receive `403 Forbidden` on any mutation or write query.

---

## 9. Out of Scope (Deferred to V2)
- **PostgreSQL & NoSQL GUI:** PostgreSQL adapter (and Redis/MongoDB if needed) deferred to V2; V1 delivers MySQL/MariaDB.
- **CloudPanel-style per-app provisioning:** Auto-installing PHP-FPM versions, Node/Python runtimes, Varnish Cache, ProFTPD/SSH chroot users, or Let's Encrypt issuance inside the Sites modal (use existing `Services`, `SSL`, `Accounts`, `Cron`, `Firewall`, `Logs` tabs).
- **Direct remote TCP DB connections from browser/central server:** All DB access goes through `pantau-agent` on the target host.
