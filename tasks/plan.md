# Implementation Plan: Sites & Database Management — V1

Source spec: [SPEC-sites-and-databases-v1.md](file:///home/bos/pantau-server/spec/SPEC-sites-and-databases-v1.md)

## Overview
Build the **`Sites`** tab in **Asset Details** (`ServerWorkspaceModal.vue`) and **`SitesManagerModal.vue`** (Modal / Full Window / Pop-out New Browser Tab) with three sub-tabs: **`List`** (auto-detected + manual sites with clickable directory path to File Manager and `Actions ▾`), **`Vhost`** (web server config editor + Save + Test Config + Reload/Restart), and **`Database`** (HeidiSQL-style MySQL/MariaDB manager executed locally via `pantau-agent`), plus conditional **`Test Config`** in Asset Details -> **`Services`** tab and granular RBAC permissions (`can_manage_sites`, `can_manage_databases`).

## Architecture Decisions
- **Reuse `file_dispatcher` RPC channel:** Reuse `FileManagerDispatcher` (`file_dispatcher`) in `agent_pantau.py` + `server/` for low-latency synchronous RPC (`detect_sites`, `test_webserver_config`, `db_exec`) instead of polling `Command` table with 5-10s delays.
- **Credential Security:** Encrypt `ServerDbProfile` passwords at rest using `HMAC/Fernet`-compatible key derived from `settings.secret_key` (or `cryptography.fernet` if installed, else stdlib PBKDF2 + XOR/HMAC—let's check what's in `env/`). Never pass DB passwords on CLI argv; write temporary `0600` MySQL defaults-file on the agent side and unlink in `finally`.
- **Manual Override Preservation:** Store `ServerSite` rows in `pantau_db` with `source` (`auto` | `manual`) and `is_overridden` flag so periodic/on-demand auto-detection merges new vhosts without clobbering Operator edits or deletions.
- **Component Modularity:** Keep all `.vue` files under 250 lines (`SitesManagerModal.vue`, `WorkspaceSitesTab.vue`, `SitesListPane.vue`, `WebServerConfigPane.vue`, `DbHeidiPane.vue`, `DbHeidiTree.vue`, `DbHeidiQueryPane.vue`).

## Task List

### Phase 1: Foundation (RBAC, DB Models, Agent Handlers)
- [ ] Task 1: Add `can_manage_sites` & `can_manage_databases` RBAC permissions + `ServerSite` & `ServerDbProfile` InnoDB models + schemas
- [ ] Task 2: Add `agent_pantau.py` handlers for `detect_sites`, `test_webserver_config`, and `db_exec` (MySQL/MariaDB via stdlib `subprocess` + `0600` defaults-file)

### Checkpoint: Foundation
- [ ] `compileall -q` passes on `server/` and `agent/`
- [ ] Unit tests for RBAC, credential encryption, and agent handler command builders pass

### Phase 2: Backend API & Services (Vertical Slices)
- [ ] Task 3: Implement `site_db_service.py` & `routers/sites.py` (sites list/sync/CRUD, vhost read/save/test-config/reload) + `Services` tab `test-config` endpoint
- [ ] Task 4: Implement `routers/databases.py` (DB profile CRUD with encrypted credentials, schema tree, table data/structure, SQL runner, export/import, user/privileges) and register routers in `server/main.py`

### Checkpoint: Backend API
- [ ] `compileall -q` passes
- [ ] API/unit tests pass for Sites, Vhost Test Config, Services Test Config, Databases, and RBAC (Viewer 403)

### Phase 3: Frontend UI (Asset Details + SitesManagerModal + Services Test Config)
- [ ] Task 5: Add `Test Config` to `WorkspaceServiceActionMenu.vue` & `Services` tab for web server units (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`)
- [ ] Task 6: Add `Sites` tab to `useWorkspaceState.js` / `WorkspaceSubTabsBar.vue` / `WorkspaceTabsBody.vue` + `SitesManagerModal.vue` (Full Window + Pop-out tab) + `SitesListPane.vue` (5-col table, clickable path -> File Manager, `Actions ▾`)
- [ ] Task 7: Implement `WebServerConfigPane.vue` (`Vhost` sub-tab: config selector, editor, Save, Test Config, Reload/Restart)
- [ ] Task 8: Implement `DbHeidiPane.vue` & sub-components (`Database` sub-tab: HeidiSQL-style profile bar, DB/table tree, Data/Structure/Query/Users/Export-Import) + `i18n/en.js` + `Settings` RBAC permission labels

### Checkpoint: Full Build & End-to-End Verification
- [ ] `npm run build` and `compileall -q` pass 100%
- [ ] Update `DEVELOPMENT.md` with new architecture, models, endpoints, and permissions
- [ ] Verify rendered UI with Moli (`moli-webfetch` / `moli-cdp-server`)
- [ ] Execute `sop-pantau` release (`tools/sop_release.py`), restart `pantau-server`, and verify 100% fleet SQL report in `pantau_db`

## Risks and Mitigations
| Risk | Impact | Mitigation |
|---|---|---|
| Target host lacks `mysql` CLI or uses unix socket auth | Medium | Support socket/TCP in `ServerDbProfile` and return clear NOC error if `mysql` binary is missing |
| `Test Config` run on non-webserver unit | High | Enforce strict server-side + agent-side allowlist (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`) |
| Password leakage via `ps aux` or API response | High | Never pass password on CLI args (use `0600` temp defaults-file); strip password in Pydantic response schemas |
