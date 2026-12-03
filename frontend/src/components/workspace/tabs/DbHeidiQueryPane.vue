<template>
  <div class="flex flex-col h-full space-y-2 font-mono text-xs">
    <div class="flex items-center justify-between gap-2">
      <span class="text-[11px] text-gray-400">Active DB: <strong class="text-cyan-300">{{ selectedDb || '(none)' }}</strong></span>
      <button type="button" :disabled="!isOnline || running || !sql.trim()" @click="run" class="px-3 py-1 rounded bg-emerald-700 hover:bg-emerald-600 text-white font-bold cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : (!sql.trim() ? 'Enter SQL query first' : 'Execute SQL query (Ctrl+Enter)')">
        {{ running ? 'Running...' : 'Run Query (Ctrl+Enter)' }}
      </button>
    </div>
    <textarea
      v-model="sql"
      @keydown.ctrl.enter.prevent="run"
      spellcheck="false"
      rows="6"
      placeholder="SELECT * FROM users LIMIT 50;"
      class="w-full bg-noc-void border border-gray-800 rounded-lg p-2.5 text-gray-100 font-mono text-xs focus:outline-none focus:border-cyan-500 resize-y"
    ></textarea>
    <div v-if="result" class="flex-1 overflow-auto border border-gray-800 rounded-lg bg-noc-void/60 p-2">
      <div v-if="!result.ok" class="text-rose-300 whitespace-pre-wrap">{{ result.error }}</div>
      <div v-else-if="!result.columns?.length" class="text-emerald-300">
        {{ result.message || 'Query executed.' }} <span v-if="result.elapsed_ms" class="text-gray-400">({{ result.elapsed_ms }} ms)</span>
      </div>
      <div v-else class="space-y-1">
        <div class="text-[11px] text-gray-400">{{ result.row_count }} rows ({{ result.elapsed_ms }} ms)</div>
        <table class="w-full text-left border-collapse text-[11px]">
          <thead>
            <tr class="border-b border-gray-800 bg-noc-surface/60 text-gray-300">
              <th v-for="col in result.columns" :key="col" class="px-2 py-1 border-r border-gray-800/60">{{ col }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(r, idx) in result.rows" :key="idx" class="hover:bg-cyan-950/20">
              <td v-for="(val, ci) in r" :key="ci" class="px-2 py-1 border-r border-gray-800/40 max-w-[260px] truncate" :class="val === null ? 'text-gray-500 italic' : 'text-gray-200'">
                {{ val === null ? 'NULL' : val }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'

const props = defineProps({
  serverId: { type: [Number, String], required: true },
  profileId: { type: Number, required: true },
  selectedDb: { type: String, default: '' },
  isOnline: { type: Boolean, default: true },
})

const sql = ref('SHOW TABLES;')
const running = ref(false)
const result = ref(null)

watch(() => [props.profileId, props.selectedDb], () => { result.value = null })

async function run() {
  if (!props.isOnline || !sql.value.trim()) return
  running.value = true
  try {
    result.value = await apiFetch(`/api/servers/${props.serverId}/databases/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ profile_id: props.profileId, database: props.selectedDb || null, sql: sql.value }),
    })
  } catch (e) {
    result.value = { ok: false, error: e?.message || 'Query execution failed' }
  } finally {
    running.value = false
  }
}
</script>
