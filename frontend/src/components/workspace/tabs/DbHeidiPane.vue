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
        <button v-if="activeProfileId" type="button" :disabled="!isOnline || testingConn" @click="testConnection" class="px-2 py-1 rounded bg-sky-800/80 hover:bg-sky-700 text-sky-100 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Test MySQL connection'">{{ testingConn ? 'Testing...' : 'Test' }}</button>
        <button v-if="canManage && activeProfileId" type="button" @click="askDeleteProfile" class="px-2 py-1 rounded bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer">Delete</button>
      </div>
      <div v-if="activeProfileId" class="flex items-center gap-1.5">
        <button v-if="canManage" type="button" :disabled="!isOnline" @click="openCreateDbModal" class="px-2.5 py-1 rounded bg-emerald-800/80 hover:bg-emerald-700 text-emerald-100 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Create new database'">+ New DB</button>
        <button v-if="selectedDb" type="button" :disabled="!isOnline || exporting" @click="exportSql" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-cyan-300 border border-cyan-700/50 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Export SQL dump'">{{ exporting ? 'Exporting...' : 'Export SQL' }}</button>
        <button v-if="canManage && selectedDb" type="button" :disabled="!isOnline" @click="modalError = ''; showImportModal = true" class="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-amber-300 border border-amber-700/50 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Import SQL into selected database'">Import SQL</button>
      </div>
    </div>

    <div v-if="feedback" class="px-3 py-1.5 rounded border flex items-center justify-between" :class="feedback.ok ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/40 border-rose-700/60 text-rose-200'">
      <span>{{ feedback.msg }}</span>
      <button type="button" @click="feedback = null" class="text-gray-400 hover:text-white cursor-pointer" title="Dismiss">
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
              <button v-if="canManage" type="button" :disabled="!isOnline" @click="modalError = ''; showUserModal = true" class="px-2.5 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Create DB user'">+ Create DB User</button>
            </div>
            <div class="overflow-x-auto border border-gray-800 rounded">
              <table class="w-full text-left border-collapse text-[11px]">
                <thead><tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300"><th class="px-3 py-1.5">Username</th><th class="px-3 py-1.5">Host</th><th class="px-3 py-1.5 text-right">Actions</th></tr></thead>
                <tbody class="divide-y divide-gray-800/50">
                  <tr v-for="(u, idx) in dbUsers" :key="idx">
                    <td class="px-3 py-1.5 text-gray-100">{{ u[0] }}</td>
                    <td class="px-3 py-1.5 text-cyan-300">{{ u[1] }}</td>
                    <td class="px-3 py-1.5 text-right">
                      <button v-if="canManage && !SYSTEM_DB_USERS.has(u[0])" type="button" :disabled="!isOnline" @click="askDropDbUser(u[0], u[1])" class="inline-flex items-center justify-center w-[26px] h-[26px] rounded-[4px] bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : `Drop ${u[0]}@${u[1]}`">
                        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
                      </button>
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
import { onMounted, ref, watch } from 'vue'
import { useDbHeidi } from '../../../utils/useDbHeidi'
import DbHeidiTree from './DbHeidiTree.vue'
import DbHeidiDataPane from './DbHeidiDataPane.vue'
import DbHeidiQueryPane from './DbHeidiQueryPane.vue'
import DbHeidiModals from './DbHeidiModals.vue'

const SYSTEM_DB_USERS = new Set(['root', 'mysql.sys', 'mysql.session', 'mysql.infoschema', 'mariadb.sys', 'debian-sys-maint'])

const props = defineProps({ serverId: { type: [Number, String], required: true }, canManage: Boolean, isOnline: { type: Boolean, default: true } })
const emit = defineEmits(['modal-open-change'])
const dataModalOpen = ref(false)

const {
  profiles, activeProfileId, activeProfile, databases, tables, selectedDb, selectedTable, paneTab,
  loadingSchemas, loadingTables, testingConn, exporting, feedback, tableData, dataOffset, tableStruct,
  dbUsers, modalError, modalBusy, showProfileModal, editingProfileId, showCreateDbModal,
  showImportModal, importSqlText, showUserModal, confirmPrompt, pForm, dbForm, uForm,
  loadProfiles, onProfileChange, testConnection, loadSchemas, selectDatabase, selectTable,
  loadTableData, switchPaneTab, openProfileModal, saveProfile, askDeleteProfile, askDropDbUser,
  runConfirmAction, openCreateDbModal, createDatabase, exportSql, runImportSql, createDbUser,
} = useDbHeidi(props)

watch([showProfileModal, showCreateDbModal, showImportModal, showUserModal, confirmPrompt, dataModalOpen],
  (vals) => emit('modal-open-change', vals.some(Boolean)))

onMounted(loadProfiles)
</script>
