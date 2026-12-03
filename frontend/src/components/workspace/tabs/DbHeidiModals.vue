<template>
  <Teleport to="body">
    <div v-if="showProfileModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-md p-4 space-y-2.5 font-mono text-xs">
        <div class="flex items-center justify-between border-b border-gray-800 pb-2">
          <h3 class="font-bold text-cyan-300">{{ editingProfileId ? 'Edit DB Profile' : 'New DB Profile' }}</h3>
          <button type="button" @click="$emit('update:showProfileModal', false)" class="text-gray-400 hover:text-white cursor-pointer">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div v-if="modalError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ modalError }}</div>
        <div><label class="text-gray-400 block mb-1">Profile Name</label><input v-model="pForm.name" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="Local MariaDB" /></div>
        <div class="grid grid-cols-3 gap-2">
          <div class="col-span-2"><label class="text-gray-400 block mb-1">Host</label><input v-model="pForm.host" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" /></div>
          <div><label class="text-gray-400 block mb-1">Port</label><input v-model.number="pForm.port" type="number" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" /></div>
        </div>
        <div><label class="text-gray-400 block mb-1">Unix Socket (Optional)</label><input v-model="pForm.socket_path" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="/run/mysqld/mysqld.sock" /></div>
        <div class="grid grid-cols-2 gap-2">
          <div><label class="text-gray-400 block mb-1">Username</label><input v-model="pForm.username" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" /></div>
          <div><label class="text-gray-400 block mb-1">Password</label><input v-model="pForm.password" type="password" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" :placeholder="editingProfileId ? '(unchanged)' : ''" /></div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
          <button type="button" @click="$emit('update:showProfileModal', false)" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
          <button type="button" :disabled="busy" @click="$emit('save-profile')" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="busy ? 'Saving DB profile...' : 'Save DB profile'">{{ busy ? 'Saving...' : 'Save' }}</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateDbModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-emerald-500/50 rounded-xl w-full max-w-sm p-4 space-y-2.5 font-mono text-xs">
        <div class="flex items-center justify-between border-b border-gray-800 pb-2">
          <h3 class="font-bold text-emerald-300">Create Database</h3>
          <button type="button" @click="$emit('update:showCreateDbModal', false)" class="text-gray-400 hover:text-white cursor-pointer">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div v-if="modalError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ modalError }}</div>
        <div><label class="text-gray-400 block mb-1">Database Name</label><input v-model="dbForm.database" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" placeholder="app_production" /></div>
        <div><label class="text-gray-400 block mb-1">Charset</label><input v-model="dbForm.charset" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" /></div>
        <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
          <button type="button" @click="$emit('update:showCreateDbModal', false)" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
          <button type="button" :disabled="busy" @click="$emit('create-db')" class="px-3 py-1.5 rounded bg-emerald-700 hover:bg-emerald-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="busy ? 'Creating database...' : 'Create database'">{{ busy ? 'Creating...' : 'Create' }}</button>
        </div>
      </div>
    </div>

    <div v-if="showImportModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-lg p-4 space-y-3 font-mono text-xs">
        <div class="flex items-center justify-between border-b border-gray-800 pb-2">
          <h3 class="font-bold text-amber-300">Import SQL into {{ selectedDb }}</h3>
          <button type="button" @click="$emit('update:showImportModal', false)" class="text-gray-400 hover:text-white cursor-pointer">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div v-if="modalError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ modalError }}</div>
        <div>
          <label class="text-gray-400 block mb-1">Load from .sql file (Optional)</label>
          <input type="file" accept=".sql,.txt" @change="onSqlFile" class="text-[11px] text-gray-300 file:mr-2 file:py-1 file:px-2.5 file:rounded file:border-0 file:bg-gray-800 file:text-cyan-300 hover:file:bg-gray-700 cursor-pointer" />
        </div>
        <textarea :value="importSqlText" @input="$emit('update:importSqlText', $event.target.value)" rows="10" placeholder="Paste SQL statements here..." class="w-full bg-noc-void border border-gray-700 rounded p-2 text-gray-100"></textarea>
        <div class="flex justify-end gap-2">
          <button type="button" @click="$emit('update:showImportModal', false)" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
          <button type="button" :disabled="busy || !importSqlText.trim()" @click="$emit('run-import')" class="px-3 py-1.5 rounded bg-amber-600 hover:bg-amber-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!importSqlText.trim() ? 'Paste or load an SQL file first' : (busy ? 'Importing SQL...' : 'Execute SQL import')">{{ busy ? 'Importing...' : 'Execute Import' }}</button>
        </div>
      </div>
    </div>

    <div v-if="showUserModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-sm p-4 space-y-2.5 font-mono text-xs">
        <div class="flex items-center justify-between border-b border-gray-800 pb-2">
          <h3 class="font-bold text-cyan-300">Create DB User</h3>
          <button type="button" @click="$emit('update:showUserModal', false)" class="text-gray-400 hover:text-white cursor-pointer">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div v-if="modalError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ modalError }}</div>
        <input v-model="uForm.db_user" placeholder="Username" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
        <input v-model="uForm.db_host" placeholder="Host (localhost or %)" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
        <input v-model="uForm.password" type="password" placeholder="Password" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
        <input v-model="uForm.database" placeholder="Grant DB (* or db_name)" class="w-full bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-100" />
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" @click="$emit('update:showUserModal', false)" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
          <button type="button" :disabled="busy" @click="$emit('create-user')" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="busy ? 'Creating DB user...' : 'Create user and grant privileges'">{{ busy ? 'Creating...' : 'Create & Grant' }}</button>
        </div>
      </div>
    </div>

    <div v-if="confirmPrompt" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
      <div class="bg-noc-surface border border-rose-500/50 rounded-xl w-full max-w-sm p-4 space-y-3 font-mono text-xs">
        <h3 class="font-bold text-rose-300 text-sm">{{ confirmPrompt.title }}</h3>
        <p class="text-gray-300">{{ confirmPrompt.message }}</p>
        <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
          <button type="button" @click="$emit('cancel-confirm')" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
          <button type="button" :disabled="busy" @click="$emit('accept-confirm')" class="px-3 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="busy ? 'Working...' : 'Confirm action'">{{ busy ? 'Working...' : 'Confirm' }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({
  showProfileModal: Boolean,
  editingProfileId: { type: Number, default: null },
  pForm: { type: Object, required: true },
  showCreateDbModal: Boolean,
  dbForm: { type: Object, required: true },
  showImportModal: Boolean,
  selectedDb: { type: String, default: '' },
  importSqlText: { type: String, default: '' },
  showUserModal: Boolean,
  uForm: { type: Object, required: true },
  confirmPrompt: { type: Object, default: null },
  modalError: { type: String, default: '' },
  busy: Boolean,
})
const emit = defineEmits([
  'update:showProfileModal', 'update:showCreateDbModal', 'update:showImportModal',
  'update:importSqlText', 'update:showUserModal',
  'save-profile', 'create-db', 'run-import', 'create-user', 'cancel-confirm', 'accept-confirm',
])

function onSqlFile(ev) {
  const file = ev.target.files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => { emit('update:importSqlText', String(reader.result || '')) }
  reader.readAsText(file)
}

useModalEsc(() => props.showProfileModal, () => emit('update:showProfileModal', false))
useModalEsc(() => props.showCreateDbModal, () => emit('update:showCreateDbModal', false))
useModalEsc(() => props.showImportModal, () => emit('update:showImportModal', false))
useModalEsc(() => props.showUserModal, () => emit('update:showUserModal', false))
useModalEsc(() => Boolean(props.confirmPrompt), () => emit('cancel-confirm'))
</script>
