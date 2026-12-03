import { computed, ref } from 'vue'
import { apiFetch } from './api'

export function useDbHeidi(props) {
  const profiles = ref([]); const activeProfileId = ref(null); const databases = ref([]); const tables = ref([])
  const selectedDb = ref(''); const selectedTable = ref(''); const paneTab = ref('data')
  const loadingSchemas = ref(false); const loadingTables = ref(false); const testingConn = ref(false); const exporting = ref(false)
  const feedback = ref(null); const tableData = ref({ columns: [], rows: [], total_rows: 0 }); const dataOffset = ref(0)
  const tableStruct = ref(null); const dbUsers = ref([]); const modalError = ref(''); const modalBusy = ref(false)
  const showProfileModal = ref(false); const editingProfileId = ref(null); const showCreateDbModal = ref(false)
  const showImportModal = ref(false); const importSqlText = ref(''); const showUserModal = ref(false)
  const confirmPrompt = ref(null)
  const pForm = ref({ name: 'Local MySQL', host: '127.0.0.1', port: 3306, socket_path: '', username: 'root', password: '' })
  const dbForm = ref({ database: '', charset: 'utf8mb4' })
  const uForm = ref({ db_user: '', db_host: 'localhost', password: '', database: '*' })
  const activeProfile = computed(() => profiles.value.find(p => p.id === activeProfileId.value) || null)

  function resetSelection() {
    selectedDb.value = ''; selectedTable.value = ''; tables.value = []; dbUsers.value = []
    tableData.value = { columns: [], rows: [], total_rows: 0 }; tableStruct.value = null
  }

  async function loadProfiles() {
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/profiles`)
      profiles.value = res.profiles || []
      if (profiles.value.length && !activeProfileId.value && props.isOnline) {
        activeProfileId.value = profiles.value[0].id
        await loadSchemas()
      }
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load DB profiles' } }
  }

  async function onProfileChange() {
    resetSelection(); databases.value = []
    if (activeProfileId.value && props.isOnline) {
      await loadSchemas()
      if (paneTab.value === 'users') await loadDbUsers()
    }
  }

  async function testConnection() {
    testingConn.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/profiles/${activeProfileId.value}/test`, { method: 'POST' })
      feedback.value = res.ok ? { ok: true, msg: `Connected: ${res.rows?.[0]?.[0] || 'MySQL OK'}` } : { ok: false, msg: res.error || 'Connection failed' }
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Test failed' } } finally { testingConn.value = false }
  }

  async function loadSchemas() {
    if (!activeProfileId.value || !props.isOnline) return
    loadingSchemas.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/schemas?profile_id=${activeProfileId.value}`)
      if (!res.ok) { feedback.value = { ok: false, msg: res.error || 'Failed to load schemas' }; databases.value = []; return }
      databases.value = (res.rows || []).map(r => ({ name: r[0], size_bytes: r[1], table_count: r[2] }))
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load schemas' }; databases.value = [] } finally { loadingSchemas.value = false }
  }

  async function selectDatabase(dbName) {
    selectedDb.value = dbName; selectedTable.value = ''
    tableData.value = { columns: [], rows: [], total_rows: 0 }; tableStruct.value = null; loadingTables.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/tables?profile_id=${activeProfileId.value}&database=${encodeURIComponent(dbName)}`)
      if (!res.ok) { feedback.value = { ok: false, msg: res.error || 'Failed to load tables' }; tables.value = []; return }
      tables.value = (res.rows || []).map(r => ({ name: r[0], engine: r[1], rows_est: r[2] }))
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load tables' } } finally { loadingTables.value = false }
  }

  async function selectTable(tbl) { selectedTable.value = tbl; dataOffset.value = 0; if (paneTab.value === 'structure') await loadStructure(); else await loadTableData() }

  async function loadTableData() {
    if (!selectedDb.value || !selectedTable.value) return
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/data?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}&table=${encodeURIComponent(selectedTable.value)}&limit=100&offset=${dataOffset.value}`)
      tableData.value = res.ok ? res : { columns: [], rows: [], total_rows: 0 }
      if (!res.ok) feedback.value = { ok: false, msg: res.error || 'Failed to load table data' }
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load table data' } }
  }

  async function loadStructure() {
    if (!selectedDb.value || !selectedTable.value) return
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/structure?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}&table=${encodeURIComponent(selectedTable.value)}`)
      tableStruct.value = res
      if (!res.ok) feedback.value = { ok: false, msg: res.error || 'Failed to load table structure' }
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load table structure' } }
  }

  async function switchPaneTab(t) { paneTab.value = t; if (t === 'data') await loadTableData(); else if (t === 'structure') await loadStructure(); else if (t === 'users') await loadDbUsers() }

  async function loadDbUsers() {
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/users?profile_id=${activeProfileId.value}`)
      dbUsers.value = res.ok ? (res.rows || []) : []
      if (!res.ok) feedback.value = { ok: false, msg: res.error || 'Failed to list DB users' }
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to list DB users' } }
  }

  function openProfileModal(p) {
    editingProfileId.value = p?.id || null; modalError.value = ''
    pForm.value = p ? { name: p.name, host: p.host, port: p.port, socket_path: p.socket_path || '', username: p.username, password: '' } : { name: 'Local MySQL', host: '127.0.0.1', port: 3306, socket_path: '', username: 'root', password: '' }
    showProfileModal.value = true
  }

  async function saveProfile() {
    if (!pForm.value.name.trim() || !pForm.value.username.trim()) { modalError.value = 'Profile Name and Username are required.'; return }
    modalBusy.value = true; modalError.value = ''
    try {
      const url = editingProfileId.value ? `/api/servers/${props.serverId}/databases/profiles/${editingProfileId.value}` : `/api/servers/${props.serverId}/databases/profiles`
      await apiFetch(url, { method: editingProfileId.value ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(pForm.value) })
      showProfileModal.value = false; feedback.value = { ok: true, msg: 'DB profile saved.' }; await loadProfiles()
    } catch (e) { modalError.value = e?.message || 'Failed to save DB profile' } finally { modalBusy.value = false }
  }

  function askDeleteProfile() { confirmPrompt.value = { kind: 'profile', title: 'Delete DB Profile', message: `Delete connection profile '${activeProfile.value?.name}'?` } }
  function askDropDbUser(u, h) { confirmPrompt.value = { kind: 'user', u, h, title: 'Drop DB User', message: `Drop MySQL user '${u}'@'${h}'?` } }

  async function runConfirmAction() {
    const c = confirmPrompt.value; if (!c) return
    modalBusy.value = true
    try {
      if (c.kind === 'profile') {
        await apiFetch(`/api/servers/${props.serverId}/databases/profiles/${activeProfileId.value}`, { method: 'DELETE' })
        activeProfileId.value = null; databases.value = []; resetSelection(); feedback.value = { ok: true, msg: 'DB profile deleted.' }; await loadProfiles()
      } else if (c.kind === 'user') {
        const res = await apiFetch(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ profile_id: activeProfileId.value, action: 'drop', db_user: c.u, db_host: c.h }) })
        feedback.value = res.ok ? { ok: true, msg: `Dropped '${c.u}'@'${c.h}'.` } : { ok: false, msg: res.error || 'Failed to drop user' }
        if (res.ok) await loadDbUsers()
      }
      confirmPrompt.value = null
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Action failed' }; confirmPrompt.value = null } finally { modalBusy.value = false }
  }

  function openCreateDbModal() { modalError.value = ''; dbForm.value = { database: '', charset: 'utf8mb4' }; showCreateDbModal.value = true }

  async function createDatabase() {
    if (!dbForm.value.database.trim()) { modalError.value = 'Database name is required.'; return }
    modalBusy.value = true; modalError.value = ''
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/create-db`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ profile_id: activeProfileId.value, database: dbForm.value.database.trim(), charset: dbForm.value.charset }) })
      if (!res.ok) { modalError.value = res.error || 'Failed to create database'; return }
      showCreateDbModal.value = false; feedback.value = { ok: true, msg: `Database '${dbForm.value.database.trim()}' created.` }; await loadSchemas()
    } catch (e) { modalError.value = e?.message || 'Failed to create database' } finally { modalBusy.value = false }
  }

  async function exportSql() {
    exporting.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/export?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}`)
      if (!res.ok) { feedback.value = { ok: false, msg: res.error || 'Export failed' }; return }
      const blob = new Blob([res.sql], { type: 'application/sql' }); const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = `${selectedDb.value}.sql`; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
    } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Export failed' } } finally { exporting.value = false }
  }

  async function runImportSql() {
    modalBusy.value = true; modalError.value = ''
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/databases/import`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ profile_id: activeProfileId.value, database: selectedDb.value, sql_content: importSqlText.value }) })
      if (!res.ok) { modalError.value = res.error || 'Import failed'; return }
      showImportModal.value = false; importSqlText.value = ''; feedback.value = { ok: true, msg: 'SQL imported successfully.' }; await selectDatabase(selectedDb.value)
    } catch (e) { modalError.value = e?.message || 'Import failed' } finally { modalBusy.value = false }
  }

  async function createDbUser() {
    if (!uForm.value.db_user.trim()) { modalError.value = 'Username is required.'; return }
    modalBusy.value = true; modalError.value = ''
    try {
      const r1 = await apiFetch(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ profile_id: activeProfileId.value, action: 'create', ...uForm.value }) })
      if (!r1.ok) { modalError.value = r1.error || 'Failed to create DB user'; return }
      const r2 = await apiFetch(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ profile_id: activeProfileId.value, action: 'grant', ...uForm.value }) })
      if (!r2.ok) { modalError.value = r2.error || 'User created, but GRANT failed'; return }
      showUserModal.value = false; feedback.value = { ok: true, msg: `Created user '${uForm.value.db_user}'.` }; await loadDbUsers()
    } catch (e) { modalError.value = e?.message || 'Failed to create DB user' } finally { modalBusy.value = false }
  }

  return {
    profiles, activeProfileId, activeProfile, databases, tables, selectedDb, selectedTable, paneTab,
    loadingSchemas, loadingTables, testingConn, exporting, feedback, tableData, dataOffset, tableStruct,
    dbUsers, modalError, modalBusy, showProfileModal, editingProfileId, showCreateDbModal,
    showImportModal, importSqlText, showUserModal, confirmPrompt, pForm, dbForm, uForm,
    loadProfiles, onProfileChange, testConnection, loadSchemas, selectDatabase, selectTable,
    loadTableData, switchPaneTab, openProfileModal, saveProfile, askDeleteProfile, askDropDbUser,
    runConfirmAction, openCreateDbModal, createDatabase, exportSql, runImportSql, createDbUser,
  }
}
