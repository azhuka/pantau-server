# Task List: Sites & Database Management — V1

## Phase 1: Foundation
- [ ] Task 1: Add `can_manage_sites` & `can_manage_databases` RBAC permissions, `ServerSite` & `ServerDbProfile` models, and Pydantic schemas
  - Acceptance: `OPERATOR_PERMISSIONS` includes both keys; `ServerSite` & `ServerDbProfile` tables auto-create in `pantau_db`; schemas never expose `password_encrypted`
  - Verify: `env/bin/python3 -m compileall -q server`
  - Files: `server/security_auth.py`, `server/models/site_db.py`, `server/models/__init__.py`, `server/schemas/site_db.py`
- [ ] Task 2: Add `agent_pantau.py` RPC handlers (`detect_sites`, `test_webserver_config`, `db_exec`)
  - Acceptance: Pure Python stdlib; `detect_sites` parses Nginx/Apache2/OLS vhosts; `test_webserver_config` validates allowlisted web servers; `db_exec` runs MySQL/MariaDB queries/dumps via `0600` temp defaults-file
  - Verify: `env/bin/python3 -m compileall -q agent`
  - Files: `agent/agent_pantau.py`

## Checkpoint: Foundation
- [ ] Backend & Agent syntax checks pass; unit tests for RBAC, encryption, and agent helpers pass

## Phase 2: Backend API & Services
- [ ] Task 3: Implement `site_db_service.py` & `routers/sites.py` (Sites CRUD/sync, Vhost read/save/test-config/reload, Services `test-config`)
  - Acceptance: RBAC enforced (`403` for Viewer/unauthorized Operator); manual edits preserved across sync; audit log recorded on mutations
  - Verify: `env/bin/python3 -m compileall -q server` + backend tests
  - Files: `server/services/site_db_service.py`, `server/routers/sites.py`, `server/main.py`
- [ ] Task 4: Implement `routers/databases.py` (DB profiles, schema tree, table data/structure, SQL query, export/import, DB users)
  - Acceptance: Encrypted credentials at rest; `can_manage_databases` enforced on mutations/write queries; Viewer read-only
  - Verify: `env/bin/python3 -m compileall -q server` + backend tests
  - Files: `server/services/site_db_service.py`, `server/routers/databases.py`, `server/main.py`

## Checkpoint: Backend API
- [ ] All backend unit/API tests pass; `compileall -q` passes

## Phase 3: Frontend UI & Release
- [ ] Task 5: Add conditional `Test Config` to `WorkspaceServiceActionMenu.vue` & `Services` tab
  - Acceptance: `Test Config` appears only for web server units (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`) and shows real output modal/banner
  - Verify: `npm run build --prefix frontend`
  - Files: `frontend/src/components/workspace/tabs/WorkspaceServiceActionMenu.vue`, `frontend/src/components/workspace/tabs/WorkspaceServicesTab.vue`, `frontend/src/utils/useWorkspaceActions.js`
- [ ] Task 6: Add `Sites` tab in `Asset Details` + `SitesManagerModal.vue` (Full Window + Pop-out tab) + `SitesListPane.vue`
  - Acceptance: 5-column `List` table (`App Name`, `Site URL`, `Web Server`, clickable `Directory Path` -> File Manager, `Actions ▾`)
  - Verify: `npm run build --prefix frontend`
  - Files: `frontend/src/utils/useWorkspaceState.js`, `frontend/src/components/workspace/WorkspaceSubTabsBar.vue`, `frontend/src/components/workspace/WorkspaceTabsBody.vue`, `frontend/src/components/workspace/SitesManagerModal.vue`, `frontend/src/components/workspace/tabs/WorkspaceSitesTab.vue`, `frontend/src/components/workspace/tabs/SitesListPane.vue`, `frontend/src/App.vue`
- [ ] Task 7: Implement `WebServerConfigPane.vue` (`Vhost` sub-tab)
  - Acceptance: Select/view/edit vhost file, `Save`, `Test Config`, `Reload`/`Restart` web server unit
  - Verify: `npm run build --prefix frontend`
  - Files: `frontend/src/components/workspace/tabs/WebServerConfigPane.vue`
- [ ] Task 8: Implement `DbHeidiPane.vue` (`Database` sub-tab), `i18n/en.js`, `DEVELOPMENT.md`, Moli UI check, and `sop-pantau` release
  - Acceptance: HeidiSQL-style DB/table tree, Data/Structure/Query/Users/Export-Import; `npm run build` & `compileall -q` pass; Moli check clean; `sop-pantau` release + 100% fleet SQL verification
  - Verify: `compileall -q`, `npm run build`, Moli inspection, SQL fleet query
  - Files: `frontend/src/components/workspace/tabs/DbHeidiPane.vue`, `frontend/src/components/workspace/tabs/DbHeidiTree.vue`, `frontend/src/components/workspace/tabs/DbHeidiQueryPane.vue`, `frontend/src/i18n/en.js`, `DEVELOPMENT.md`
