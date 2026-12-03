<template>
  <div class="flex flex-col h-full space-y-2.5 font-mono text-xs">
    <!-- Top Connection & Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 bg-noc-void/70 border border-gray-800 rounded-lg px-3 py-2">
      <div class="flex flex-wrap items-center gap-2">
        <select v-model="activeProfileId" @change="onProfileChange" class="bg-noc-surface border border-gray-700 rounded px-2.5 py-1 text-gray-100 min-w-[200px]">
          <option :value="null">-- Select DB Profile --</option>
          <option v-for="p in profiles" :key="p.id" :value="p.id">{{ p.name }} ({{ p.username }}@{{ p.host }}:{{ p.port }})</option>
        </select>
        <button v-if="canManage" type="button" @click="openProfileModal(null)" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer">+ Profile</button>
        <button v-if="canManage && activeProfileId" type="button" @click="openProfileModal(activeProfile)" class="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 cursor-pointer">Edit</button>
        <button v-if="activeProfileId" type="button" :disabled="testingConn" @click="testConnection" class="px-2 py-1 rounded bg-sky-800/80 hover:bg-sky-700 text-sky-100 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="testingConn ? 'Testing connection...' : 'Test DB connection'">{{ testingConn ? 'Testing...' : 'Test' }}</button>
        <button v-if="canManage && activeProfileId" type="button" @click="deleteProfile" class="px-2 py-1 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer">Delete</button>
      </div>
      <div v-if="activeProfileId" class="flex items-center gap-1.5">
        <button v-if="canManage" type="button" @click="createDatabasePrompt" class="px-2.5 py-1 rounded bg-emerald-800/80 hover:bg-emerald-700 text-emerald-100 cursor-pointer">+ New DB</button>
        <button v-if="selectedDb" type="button" @click="exportSql" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-cyan-300 border border-cyan-700/50 cursor-pointer">Export SQL</button>
        <button v-if="canManage && selectedDb" type="button" @click="showImportModal = true" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-amber-300 border border-amber-700/50 cursor-pointer">Import SQL</button>
      </div>
    </div>

    <div v-if="feedback" class="px-3 py-1.5 rounded border flex items-center justify-between" :class="feedback.ok ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/40 border-rose-700/60 text-rose-200'">
      <span>{{ feedback.msg }}</span>
      <button type="button" @click="feedback = null" class="text-gray-400 hover:text-white cursor-pointer p-0.5" title="Dismiss"><svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
    </div>

    <!-- HeidiSQL Split Body -->
    <div v-if="activeProfileId" class="flex-1 flex gap-3 min-h-[380px] overflow-hidden">
      <DbHeidiTree
        :databases="databases"
        :tables="tables"
        :selected-db="selectedDb"
        :selected-table="selectedTable"
        :loading="loadingSchemas"
        :loading-tables="loadingTables"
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
          <div v-if="paneTab === 'data'" class="space-y-2">
            <div v-if="!selectedTable" class="py-12 text-center text-gray-500">Select a table from the left schema tree to browse data.</div>
            <template v-else>
              <div class="flex items-center justify-between text-[11px] text-gray-400">
                <span>Total rows: {{ tableData.total_rows ?? 0 }}</span>
                <div class="flex items-center gap-2">
                  <button type="button" :disabled="dataOffset === 0" @click="dataOffset = Math.max(0, dataOffset - 100); loadTableData()" class="px-2 py-0.5 rounded bg-gray-800 text-gray-200 disabled:opacity-[0.38] disabled:cursor-not-allowed cursor-pointer" :title="dataOffset === 0 ? 'Already at first page' : 'Previous 100 rows'">Prev</button>
                  <button type="button" :disabled="(dataOffset + 100) >= (tableData.total_rows || 0)" @click="dataOffset += 100; loadTableData()" class="px-2 py-0.5 rounded bg-gray-800 text-gray-200 disabled:opacity-[0.38] disabled:cursor-not-allowed cursor-pointer" :title="(dataOffset + 100) >= (tableData.total_rows || 0) ? 'No more rows' : 'Next 100 rows'">Next</button>
                  <button type="button" @click="loadTableData" class="px-2 py-0.5 rounded bg-gray-800 text-cyan-300 cursor-pointer">Refresh</button>
                </div>
              </div>
              <div class="overflow-x-auto border border-gray-800 rounded">
                <table class="w-full text-left border-collapse text-[11px]">
                  <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th v-for="c in tableData.columns" :key="c" class="px-2 py-1 border-r border-gray-800/60">{{ c }}</th></tr></thead>
                  <tbody class="divide-y divide-gray-800/50">
                    <tr v-for="(r, idx) in tableData.rows" :key="idx" class="hover:bg-cyan-950/20">
                      <td v-for="(val, ci) in r" :key="ci" class="px-2 py-1 border-r border-gray-800/40 max-w-[220px] truncate" :class="val === null ? 'text-gray-500 italic' : 'text-gray-200'">{{ val === null ? 'NULL' : val }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </div>

          <div v-else-if="paneTab === 'structure'" class="space-y-3">
            <div v-if="!selectedTable" class="py-12 text-center text-gray-500">Select a table to inspect columns and indexes.</div>
            <div v-else-if="tableStruct" class="overflow-x-auto border border-gray-800 rounded">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th v-for="c in tableStruct.columns?.columns" :key="c" class="px-2 py-1">{{ c }}</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(r, i) in tableStruct.columns?.rows" :key="i"><td v-for="(v, ci) in r" :key="ci" class="px-2 py-1 text-gray-200">{{ v }}</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <DbHeidiQueryPane v-else-if="paneTab === 'query'" :server-id="serverId" :profile-id="activeProfileId" :selected-db="selectedDb" />

          <div v-else-if="paneTab === 'users'" class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-gray-400">MySQL / MariaDB Accounts</span>
              <button v-if="canManage" type="button" @click="showUserModal = true" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer">+ Create DB User</button>
            </div>
            <div class="overflow-x-auto border border-gray-800 rounded">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th class="px-3 py-1.5">Username</th><th class="px-3 py-1.5">Host</th><th class="px-3 py-1.5 text-right">Actions</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(u, idx) in dbUsers" :key="idx">
                    <td class="px-3 py-1.5 text-gray-100">{{ u[0] }}</td>
                    <td class="px-3 py-1.5 text-cyan-300">{{ u[1] }}</td>
                    <td class="px-3 py-1.5 text-right">
                      <button v-if="canManage && u[0] !== 'root'" type="button" @click="dropDbUser(u[0], u[1])" class="px-2 py-0.5 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer">Drop</button>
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
      v-model:show-import-modal="showImportModal"
      :selected-db="selectedDb"
      v-model:import-sql-text="importSqlText"
      v-model:show-user-modal="showUserModal"
      :u-form="uForm"
      @save-profile="saveProfile"
      @run-import="runImportSql"
      @create-user="createDbUser"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { apiJson } from '../../../utils/api'
import DbHeidiTree from './DbHeidiTree.vue'
import DbHeidiQueryPane from './DbHeidiQueryPane.vue'
import DbHeidiModals from './DbHeidiModals.vue'
const props = defineProps({ serverId: { type: [Number, String], required: true }, canManage: { type: Boolean, default: false } })
const profiles = ref([]); const activeProfileId = ref(null); const databases = ref([]); const tables = ref([])
const selectedDb = ref(''); const selectedTable = ref(''); const paneTab = ref('data')
const loadingSchemas = ref(false); const loadingTables = ref(false); const testingConn = ref(false)
const feedback = ref(null); const tableData = ref({ columns: [], rows: [], total_rows: 0 }); const dataOffset = ref(0)
const tableStruct = ref(null); const dbUsers = ref([]); const showProfileModal = ref(false); const editingProfileId = ref(null)
const pForm = ref({ name: 'Local MySQL', host: '127.0.0.1', port: 3306, socket_path: '', username: 'root', password: '' })
const showImportModal = ref(false); const importSqlText = ref(''); const showUserModal = ref(false)
const uForm = ref({ db_user: '', db_host: 'localhost', password: '', database: '*' })
const activeProfile = computed(() => profiles.value.find(p => p.id === activeProfileId.value) || null)
async function loadProfiles() {
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/profiles`)
    profiles.value = res.profiles || []
    if (profiles.value.length && !activeProfileId.value) { activeProfileId.value = profiles.value[0].id; await loadSchemas() }
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load DB profiles' } }
}
async function onProfileChange() { selectedDb.value = ''; selectedTable.value = ''; tables.value = []; if (activeProfileId.value) await loadSchemas() }
async function testConnection() {
  testingConn.value = true
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/profiles/${activeProfileId.value}/test`, { method: 'POST' })
    feedback.value = res.ok ? { ok: true, msg: `Connected: ${res.rows?.[0]?.[0] || 'MySQL OK'}` } : { ok: false, msg: res.error || 'Connection failed' }
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Test failed' } } finally { testingConn.value = false }
}
async function loadSchemas() {
  if (!activeProfileId.value) return
  loadingSchemas.value = true
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/schemas?profile_id=${activeProfileId.value}`)
    if (!res.ok) { feedback.value = { ok: false, msg: res.error }; databases.value = []; return }
    databases.value = (res.rows || []).map(r => ({ name: r[0], size_bytes: r[1], table_count: r[2] }))
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load schemas' } } finally { loadingSchemas.value = false }
}
async function selectDatabase(dbName) {
  selectedDb.value = dbName; selectedTable.value = ''; loadingTables.value = true
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/tables?profile_id=${activeProfileId.value}&database=${encodeURIComponent(dbName)}`)
    tables.value = (res.rows || []).map(r => ({ name: r[0], engine: r[1], rows_est: r[2] }))
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load tables' } } finally { loadingTables.value = false }
}
async function selectTable(tbl) { selectedTable.value = tbl; dataOffset.value = 0; if (paneTab.value === 'structure') await loadStructure(); else await loadTableData() }
async function loadTableData() {
  if (!selectedDb.value || !selectedTable.value) return
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/data?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}&table=${encodeURIComponent(selectedTable.value)}&limit=100&offset=${dataOffset.value}`)
    tableData.value = res.ok ? res : { columns: [], rows: [], total_rows: 0 }
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load table data' } }
}
async function loadStructure() {
  if (!selectedDb.value || !selectedTable.value) return
  try { tableStruct.value = await apiJson(`/api/servers/${props.serverId}/databases/structure?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}&table=${encodeURIComponent(selectedTable.value)}`) }
  catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load table structure' } }
}
async function switchPaneTab(t) { paneTab.value = t; if (t === 'data') await loadTableData(); else if (t === 'structure') await loadStructure(); else if (t === 'users') await loadDbUsers() }
async function loadDbUsers() {
  try { const res = await apiJson(`/api/servers/${props.serverId}/databases/users?profile_id=${activeProfileId.value}`); dbUsers.value = res.ok ? (res.rows || []) : [] }
  catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to load DB users' } }
}
function openProfileModal(p) {
  editingProfileId.value = p?.id || null
  pForm.value = p ? { name: p.name, host: p.host, port: p.port, socket_path: p.socket_path || '', username: p.username, password: '' } : { name: 'Local MySQL', host: '127.0.0.1', port: 3306, socket_path: '', username: 'root', password: '' }
  showProfileModal.value = true
}
async function saveProfile() {
  try {
    const url = editingProfileId.value ? `/api/servers/${props.serverId}/databases/profiles/${editingProfileId.value}` : `/api/servers/${props.serverId}/databases/profiles`
    await apiJson(url, { method: editingProfileId.value ? 'PUT' : 'POST', body: JSON.stringify(pForm.value) })
    showProfileModal.value = false; await loadProfiles()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to save DB profile' } }
}
async function deleteProfile() {
  try {
    await apiJson(`/api/servers/${props.serverId}/databases/profiles/${activeProfileId.value}`, { method: 'DELETE' })
    activeProfileId.value = null; databases.value = []; await loadProfiles()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to delete DB profile' } }
}
async function createDatabasePrompt() {
  const db = window.prompt('New database name:'); if (!db) return
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/create-db`, { method: 'POST', body: JSON.stringify({ profile_id: activeProfileId.value, database: db }) })
    feedback.value = res.ok ? { ok: true, msg: `Database '${db}' created.` } : { ok: false, msg: res.error }; await loadSchemas()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to create database' } }
}
async function exportSql() {
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/export?profile_id=${activeProfileId.value}&database=${encodeURIComponent(selectedDb.value)}`)
    if (!res.ok) { feedback.value = { ok: false, msg: res.error }; return }
    const blob = new Blob([res.sql], { type: 'application/sql' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `${selectedDb.value}.sql`; a.click()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to export SQL' } }
}
async function runImportSql() {
  try {
    const res = await apiJson(`/api/servers/${props.serverId}/databases/import`, { method: 'POST', body: JSON.stringify({ profile_id: activeProfileId.value, database: selectedDb.value, sql_content: importSqlText.value }) })
    showImportModal.value = false; feedback.value = res.ok ? { ok: true, msg: 'SQL imported successfully.' } : { ok: false, msg: res.error }; await selectDatabase(selectedDb.value)
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to import SQL' } }
}
async function createDbUser() {
  try {
    await apiJson(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', body: JSON.stringify({ profile_id: activeProfileId.value, action: 'create', ...uForm.value }) })
    await apiJson(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', body: JSON.stringify({ profile_id: activeProfileId.value, action: 'grant', ...uForm.value }) })
    showUserModal.value = false; await loadDbUsers()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to create DB user' } }
}
async function dropDbUser(u, h) {
  try {
    await apiJson(`/api/servers/${props.serverId}/databases/users`, { method: 'POST', body: JSON.stringify({ profile_id: activeProfileId.value, action: 'drop', db_user: u, db_host: h }) })
    await loadDbUsers()
  } catch (e) { feedback.value = { ok: false, msg: e?.message || 'Failed to drop DB user' } }
}
onMounted(loadProfiles)
</script>
