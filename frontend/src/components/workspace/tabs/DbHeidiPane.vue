<template>
  <div class="flex flex-col h-full space-y-2.5 font-mono text-xs">
    <div class="flex flex-wrap items-center justify-between gap-2 bg-noc-void/70 border border-gray-800 rounded-lg px-3 py-2">
      <div class="flex flex-wrap items-center gap-2">
        <select v-model="activeProfileId" @change="onProfileChange" class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1 text-gray-100 min-w-[200px]">
          <option :value="null">-- Select DB Profile --</option>
          <option v-for="p in profiles" :key="p.id" :value="p.id">{{ p.name }} ({{ p.username }}@{{ p.host }}:{{ p.port }})</option>
        </select>
        <button v-if="canManage" type="button" @click="openProfileModal(null)" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer">+ Profile</button>
        <button v-if="canManage && activeProfileId" type="button" @click="openProfileModal(activeProfile)" class="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 cursor-pointer">Edit</button>
        <button v-if="activeProfileId" type="button" :disabled="!isOnline || testingConn" @click="testConnection" class="px-2 py-1 rounded bg-sky-800/80 hover:bg-sky-700 text-sky-100 cursor-pointer disabled:opacity-40">{{ testingConn ? 'Testing...' : 'Test' }}</button>
        <button v-if="canManage && activeProfileId" type="button" @click="askDeleteProfile" class="px-2 py-1 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer">Delete</button>
      </div>
      <div v-if="activeProfileId" class="flex items-center gap-1.5">
        <button v-if="canManage" type="button" :disabled="!isOnline" @click="openCreateDbModal" class="px-2.5 py-1 rounded bg-emerald-800/80 hover:bg-emerald-700 text-emerald-100 cursor-pointer disabled:opacity-40">+ New DB</button>
        <button v-if="selectedDb" type="button" :disabled="!isOnline || exporting" @click="exportSql" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-cyan-300 border border-cyan-700/50 cursor-pointer disabled:opacity-40">{{ exporting ? 'Exporting...' : 'Export SQL' }}</button>
        <button v-if="canManage && selectedDb" type="button" :disabled="!isOnline" @click="modalError = ''; showImportModal = true" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-amber-300 border border-amber-700/50 cursor-pointer disabled:opacity-40">Import SQL</button>
      </div>
    </div>

    <div v-if="feedback" class="px-3 py-1.5 rounded border flex items-center justify-between" :class="feedback.ok ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/40 border-rose-700/60 text-rose-200'">
      <span>{{ feedback.msg }}</span>
      <button type="button" @click="feedback = null" class="text-gray-400 hover:text-white cursor-pointer">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    </div>

    <div v-if="activeProfileId" class="flex-1 flex gap-3 min-h-[380px] overflow-hidden">
      <DbHeidiTree
        :databases="databases"
        :tables="tables"
        :selected-db="selectedDb"
        :selected-table="selectedTable"
        :loading="loadingSchemas"
        :loading-tables="loadingTables"
        :is-online="isOnline"
        @refresh="loadSchemas"
        @select-db="selectDatabase"
        @select-table="selectTable"
      />

      <div class="flex-1 bg-noc-void/50 border border-gray-800 rounded-lg flex flex-col overflow-hidden">
        <div class="px-3 py-1.5 border-b border-gray-800 bg-noc-surface/70 flex items-center gap-1.5">
          <button v-for="t in ['data', 'structure', 'query', 'users']" :key="t" type="button" @click="switchPaneTab(t)" class="px-2.5 py-1 rounded text-xs font-semibold capitalize cursor-pointer border" :class="paneTab === t ? 'bg-cyan-950/80 text-cyan-300 border-cyan-500/60' : 'text-gray-400 hover:text-gray-100 border-transparent'">
            {{ t }}
          </button>
          <span v-if="selectedTable" class="ml-auto text-[11px] text-gray-400">{{ selectedDb }}.<strong class="text-cyan-300">{{ selectedTable }}</strong></span>
        </div>

        <div class="flex-1 overflow-auto p-3">
          <DbHeidiDataPane
            v-if="paneTab === 'data'"
            :server-id="serverId"
            :profile-id="activeProfileId"
            :selected-db="selectedDb"
            :selected-table="selectedTable"
            :table-data="tableData"
            :offset="dataOffset"
            :can-manage="canManage"
            :is-online="isOnline"
            @page="o => { dataOffset = o; loadTableData() }"
            @refresh="loadTableData"
            @modal-open-change="v => { dataModalOpen = v }"
          />

          <div v-else-if="paneTab === 'structure'" class="space-y-4">
            <div v-if="!selectedTable" class="py-12 text-center text-gray-500">Select a table to inspect columns and indexes.</div>
            <template v-else-if="tableStruct">
              <div class="overflow-x-auto border border-gray-800 rounded">
                <div class="px-2.5 py-1 bg-noc-surface/80 border-b border-gray-800 text-[11px] font-bold text-cyan-300">Columns</div>
                <table class="w-full text-left border-collapse text-[11px]">
                  <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th v-for="c in tableStruct.columns?.columns" :key="c" class="px-2 py-1">{{ c }}</th></tr></thead>
                  <tbody class="divide-y divide-gray-800/50">
                    <tr v-for="(r, i) in tableStruct.columns?.rows" :key="i"><td v-for="(v, ci) in r" :key="ci" class="px-2 py-1 text-gray-200">{{ v }}</td></tr>
                  </tbody>
                </table>
              </div>
              <div v-if="tableStruct.indexes?.columns?.length" class="overflow-x-auto border border-gray-800 rounded">
                <div class="px-2.5 py-1 bg-noc-surface/80 border-b border-gray-800 text-[11px] font-bold text-sky-300">Indexes</div>
                <table class="w-full text-left border-collapse text-[11px]">
                  <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th v-for="c in tableStruct.indexes.columns" :key="c" class="px-2 py-1">{{ c }}</th></tr></thead>
                  <tbody class="divide-y divide-gray-800/50">
                    <tr v-for="(r, i) in tableStruct.indexes.rows" :key="i"><td v-for="(v, ci) in r" :key="ci" class="px-2 py-1 text-gray-200">{{ v }}</td></tr>
                  </tbody>
                </table>
              </div>
            </template>
          </div>

          <DbHeidiQueryPane v-else-if="paneTab === 'query'" :server-id="serverId" :profile-id="activeProfileId" :selected-db="selectedDb" :is-online="isOnline" />

          <div v-else-if="paneTab === 'users'" class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-gray-400">MySQL / MariaDB Accounts</span>
              <button v-if="canManage" type="button" :disabled="!isOnline" @click="modalError = ''; showUserModal = true" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-40">+ Create DB User</button>
            </div>
            <div class="overflow-x-auto border border-gray-800 rounded">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th class="px-3 py-1.5">Username</th><th class="px-3 py-1.5">Host</th><th class="px-3 py-1.5 text-right">Actions</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(u, idx) in dbUsers" :key="idx">
                    <td class="px-3 py-1.5 text-gray-100">{{ u[0] }}</td>
                    <td class="px-3 py-1.5 text-cyan-300">{{ u[1] }}</td>
                    <td class="px-3 py-1.5 text-right">
                      <button v-if="canManage && !SYSTEM_DB_USERS.has(u[0])" type="button" :disabled="!isOnline" @click="askDropDbUser(u[0], u[1])" class="px-2 py-0.5 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer disabled:opacity-40">Drop</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div v-else class="flex-1 flex items-center justify-center border border-dashed border-gray-800 rounded-lg text-gray-500 p-8">
      Select an existing DB profile or click "+ Profile" to connect locally via pantau-agent.
    </div>

    <DbHeidiModals
      v-model:show-profile-modal="showProfileModal"
      :editing-profile-id="editingProfileId"
      :p-form="pForm"
      v-model:show-create-db-modal="showCreateDbModal"
      :db-form="dbForm"
      v-model:show-import-modal="showImportModal"
      :selected-db="selectedDb"
      v-model:import-sql-text="importSqlText"
      v-model:show-user-modal="showUserModal"
      :u-form="uForm"
      :confirm-prompt="confirmPrompt"
      :modal-error="modalError"
      :busy="modalBusy"
      @save-profile="saveProfile"
      @create-db="createDatabase"
      @run-import="runImportSql"
      @create-user="createDbUser"
      @cancel-confirm="confirmPrompt = null"
      @accept-confirm="runConfirmAction"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import DbHeidiTree from './DbHeidiTree.vue'
import DbHeidiDataPane from './DbHeidiDataPane.vue'
import DbHeidiQueryPane from './DbHeidiQueryPane.vue'
import DbHeidiModals from './DbHeidiModals.vue'

const SYSTEM_DB_USERS = new Set(['root', 'mysql.sys', 'mysql.session', 'mysql.infoschema', 'mariadb.sys', 'debian-sys-maint'])

const props = defineProps({ serverId: { type: [Number, String], required: true }, canManage: Boolean, isOnline: { type: Boolean, default: true } })
const emit = defineEmits(['modal-open-change'])

const profiles = ref([]); const activeProfileId = ref(null); const databases = ref([]); const tables = ref([])
const selectedDb = ref(''); const selectedTable = ref(''); const paneTab = ref('data')
const loadingSchemas = ref(false); const loadingTables = ref(false); const testingConn = ref(false); const exporting = ref(false)
const feedback = ref(null); const tableData = ref({ columns: [], rows: [], total_rows: 0 }); const dataOffset = ref(0)
const tableStruct = ref(null); const dbUsers = ref([]); const modalError = ref(''); const modalBusy = ref(false)
const showProfileModal = ref(false); const editingProfileId = ref(null); const showCreateDbModal = ref(false)
const showImportModal = ref(false); const importSqlText = ref(''); const showUserModal = ref(false)
const confirmPrompt = ref(null); const dataModalOpen = ref(false)
const pForm = ref({ name: 'Local MySQL', host: '127.0.0.1', port: 3306, socket_path: '', username: 'root', password: '' })
const dbForm = ref({ database: '', charset: 'utf8mb4' })
const uForm = ref({ db_user: '', db_host: 'localhost', password: '', database: '*' })
const activeProfile = computed(() => profiles.value.find(p => p.id === activeProfileId.value) || null)

watch([showProfileModal, showCreateDbModal, showImportModal, showUserModal, confirmPrompt, dataModalOpen],
  (vals) => emit('modal-open-change', vals.some(Boolean)))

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

function askDeleteProfile() {
  confirmPrompt.value = { kind: 'profile', title: 'Delete DB Profile', message: `Delete connection profile '${activeProfile.value?.name}'?` }
}

function askDropDbUser(u, h) {
  confirmPrompt.value = { kind: 'user', u, h, title: 'Drop DB User', message: `Drop MySQL user '${u}'@'${h}'?` }
}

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

onMounted(loadProfiles)
</script>
