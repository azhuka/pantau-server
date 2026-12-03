<template>
  <div class="space-y-2">
    <div v-if="!selectedTable" class="py-12 text-center text-gray-500">Select a table from the left schema tree to browse data.</div>
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-gray-400">
        <span>Total rows: {{ tableData.total_rows ?? 0 }}</span>
        <div class="flex items-center gap-2">
          <button v-if="canManage && tableData.columns?.length" type="button" :disabled="!isOnline" @click="openRowModal(null)" class="px-2 py-0.5 rounded bg-emerald-800/80 hover:bg-emerald-700 text-emerald-100 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Insert new row'">+ Insert Row</button>
          <button type="button" :disabled="offset === 0 || !isOnline" @click="$emit('page', Math.max(0, offset - 100))" class="px-2 py-0.5 rounded bg-gray-800 text-gray-200 disabled:opacity-[0.38] disabled:cursor-not-allowed cursor-pointer" :title="!isOnline ? 'Server is offline' : (offset === 0 ? 'Already on the first page' : 'Previous 100 rows')">Prev</button>
          <button type="button" :disabled="(offset + 100) >= (tableData.total_rows || 0) || !isOnline" @click="$emit('page', offset + 100)" class="px-2 py-0.5 rounded bg-gray-800 text-gray-200 disabled:opacity-[0.38] disabled:cursor-not-allowed cursor-pointer" :title="!isOnline ? 'Server is offline' : ((offset + 100) >= (tableData.total_rows || 0) ? 'Already on the last page' : 'Next 100 rows')">Next</button>
          <button type="button" :disabled="!isOnline" @click="$emit('refresh')" class="px-2 py-0.5 rounded bg-gray-800 text-cyan-300 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Refresh table data'">Refresh</button>
        </div>
      </div>

      <div v-if="rowFeedback" class="px-2.5 py-1 rounded border text-[11px]" :class="rowFeedback.ok ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-200' : 'bg-rose-950/40 border-rose-700/60 text-rose-200'">
        {{ rowFeedback.msg }}
      </div>

      <div class="overflow-x-auto border border-gray-800 rounded">
        <table class="w-full text-left border-collapse text-[11px]">
          <thead>
            <tr class="bg-noc-surface/70 border-b border-gray-800 text-gray-300">
              <th v-for="c in tableData.columns" :key="c" class="px-2 py-1 border-r border-gray-800/60">{{ c }}</th>
              <th v-if="canManage && tableData.columns?.length" class="px-2 py-1 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-if="!tableData.rows?.length"><td :colspan="(tableData.columns?.length || 1) + (canManage ? 1 : 0)" class="px-3 py-6 text-center text-gray-500">Table is empty.</td></tr>
            <tr v-for="(r, idx) in tableData.rows" :key="idx" class="hover:bg-cyan-950/20">
              <td v-for="(val, ci) in r" :key="ci" class="px-2 py-1 border-r border-gray-800/40 max-w-[220px] truncate" :class="val === null ? 'text-gray-500 italic' : 'text-gray-200'">{{ val === null ? 'NULL' : val }}</td>
              <td v-if="canManage" class="px-2 py-1 text-right whitespace-nowrap space-x-1">
                <button type="button" :disabled="!isOnline" @click="openRowModal(r)" class="inline-flex items-center justify-center w-[26px] h-[26px] rounded-[4px] bg-gray-800 hover:bg-gray-700 text-cyan-300 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Edit row'">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
                </button>
                <button type="button" :disabled="!isOnline" @click="confirmDeleteRow = r" class="inline-flex items-center justify-center w-[26px] h-[26px] rounded-[4px] bg-rose-900/70 hover:bg-rose-800 text-rose-200 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Delete row'">
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <Teleport to="body">
      <div v-if="showRowModal" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
        <div class="bg-noc-surface border border-cyan-500/50 rounded-xl w-full max-w-lg max-h-[82vh] flex flex-col p-4 space-y-2.5 font-mono text-xs">
          <div class="flex items-center justify-between border-b border-gray-800 pb-2">
            <h3 class="font-bold text-cyan-300">{{ editingOriginal ? 'Edit Row' : 'Insert Row' }} ({{ selectedTable }})</h3>
            <button type="button" @click="showRowModal = false" class="text-gray-400 hover:text-white cursor-pointer" title="Close">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div v-if="rowError" class="px-2.5 py-1.5 rounded bg-rose-950/60 border border-rose-700/70 text-rose-200 text-[11px]">{{ rowError }}</div>
          <div class="overflow-y-auto space-y-2 pr-1">
            <div v-for="col in tableData.columns" :key="col">
              <label class="text-gray-400 block mb-0.5">{{ col }}</label>
              <input v-model="rowValues[col]" class="w-full bg-noc-void border border-gray-700 rounded px-2 py-1 text-gray-100" placeholder="(leave blank or NULL)" />
            </div>
          </div>
          <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
            <button type="button" @click="showRowModal = false" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
            <button type="button" :disabled="savingRow" @click="submitRow" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="savingRow ? 'Saving row...' : 'Save row'">{{ savingRow ? 'Saving...' : 'Save' }}</button>
          </div>
        </div>
      </div>

      <div v-if="confirmDeleteRow" class="fixed inset-0 z-[100030] flex items-center justify-center bg-black/75 p-4">
        <div class="bg-noc-surface border border-rose-500/50 rounded-xl w-full max-w-sm p-4 space-y-3 font-mono text-xs">
          <h3 class="font-bold text-rose-300 text-sm">Delete Row</h3>
          <p class="text-gray-300">Delete this row from <strong class="text-white">{{ selectedDb }}.{{ selectedTable }}</strong>?</p>
          <div class="flex justify-end gap-2 pt-2 border-t border-gray-800">
            <button type="button" @click="confirmDeleteRow = null" class="px-3 py-1.5 rounded bg-gray-800 text-gray-300 cursor-pointer">Cancel</button>
            <button type="button" :disabled="savingRow" @click="deleteRow(confirmDeleteRow)" class="px-3 py-1.5 rounded bg-rose-700 hover:bg-rose-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="savingRow ? 'Deleting row...' : 'Confirm delete row'">{{ savingRow ? 'Deleting...' : 'Delete' }}</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  profileId: { type: Number, required: true },
  selectedDb: { type: String, default: '' },
  selectedTable: { type: String, default: '' },
  tableData: { type: Object, default: () => ({ columns: [], rows: [], total_rows: 0 }) },
  offset: { type: Number, default: 0 },
  canManage: Boolean,
  isOnline: { type: Boolean, default: true },
})
const emit = defineEmits(['page', 'refresh', 'modal-open-change'])

const showRowModal = ref(false); const confirmDeleteRow = ref(null); const editingOriginal = ref(null)
const rowValues = ref({}); const rowError = ref(''); const rowFeedback = ref(null); const savingRow = ref(false)

watch([showRowModal, confirmDeleteRow], ([a, b]) => emit('modal-open-change', Boolean(a || b)))

function rowToDict(row) {
  const obj = {}
  ;(props.tableData.columns || []).forEach((col, i) => { obj[col] = row[i] })
  return obj
}

function openRowModal(row) {
  rowError.value = ''
  editingOriginal.value = row ? rowToDict(row) : null
  rowValues.value = row ? rowToDict(row) : Object.fromEntries((props.tableData.columns || []).map(c => [c, '']))
  showRowModal.value = true
}

async function submitRow() {
  savingRow.value = true; rowError.value = ''
  try {
    const payload = {
      profile_id: props.profileId, database: props.selectedDb, table: props.selectedTable,
      action: editingOriginal.value ? 'update' : 'insert', values: rowValues.value, where: editingOriginal.value || {},
    }
    const res = await apiFetch(`/api/servers/${props.serverId}/databases/row`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    })
    if (!res.ok) { rowError.value = res.error || 'Row operation failed'; return }
    showRowModal.value = false
    rowFeedback.value = { ok: true, msg: editingOriginal.value ? 'Row updated.' : 'Row inserted.' }
    emit('refresh')
  } catch (e) { rowError.value = e?.message || 'Row operation failed' } finally { savingRow.value = false }
}

async function deleteRow(row) {
  savingRow.value = true
  try {
    const res = await apiFetch(`/api/servers/${props.serverId}/databases/row`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ profile_id: props.profileId, database: props.selectedDb, table: props.selectedTable, action: 'delete', values: {}, where: rowToDict(row) }),
    })
    confirmDeleteRow.value = null
    rowFeedback.value = res.ok ? { ok: true, msg: 'Row deleted.' } : { ok: false, msg: res.error || 'Delete failed' }
    if (res.ok) emit('refresh')
  } catch (e) { confirmDeleteRow.value = null; rowFeedback.value = { ok: false, msg: e?.message || 'Delete failed' } } finally { savingRow.value = false }
}

useModalEsc(() => showRowModal.value, () => { showRowModal.value = false })
useModalEsc(() => Boolean(confirmDeleteRow.value), () => { confirmDeleteRow.value = null })
</script>
