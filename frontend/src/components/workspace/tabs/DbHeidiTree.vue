<template>
  <div class="w-64 shrink-0 bg-noc-void border border-gray-800 rounded-lg flex flex-col overflow-hidden font-mono text-xs">
    <div class="px-3 py-2 border-b border-gray-800 bg-noc-surface/70 flex items-center justify-between">
      <span class="font-bold text-cyan-300">Schemas</span>
      <button type="button" :disabled="!isOnline || loading" @click="$emit('refresh')" class="text-gray-400 hover:text-cyan-300 cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed" :title="!isOnline ? 'Server is offline' : 'Refresh schemas'">
        <svg class="w-3.5 h-3.5" :class="loading ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
      </button>
    </div>
    <div class="flex-1 overflow-y-auto p-1.5 space-y-1">
      <div v-if="loading" class="p-3 text-gray-500 text-center">Loading databases...</div>
      <div v-else-if="!databases.length" class="p-3 text-gray-500 text-center">No databases loaded.</div>
      <div v-for="db in databases" :key="db.name" class="rounded overflow-hidden">
        <button
          type="button"
          @click="$emit('select-db', db.name)"
          class="w-full px-2 py-1.5 flex items-center justify-between text-left rounded hover:bg-cyan-950/40 cursor-pointer transition"
          :class="selectedDb === db.name ? 'bg-cyan-950/70 text-cyan-200 font-bold' : 'text-gray-200'"
        >
          <span class="truncate inline-flex items-center gap-1">
            <svg class="w-3 h-3 shrink-0 transition-transform" :class="selectedDb === db.name ? 'rotate-90' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>
            <span class="truncate">{{ db.name }}</span>
          </span>
          <span class="text-[10px] text-gray-400 shrink-0 ml-1">{{ db.table_count }}t</span>
        </button>
        <div v-if="selectedDb === db.name" class="pl-4 pr-1 py-1 space-y-0.5 bg-noc-surface/30">
          <div v-if="loadingTables" class="text-[11px] text-gray-500 py-1">Loading tables...</div>
          <div v-else-if="!tables.length" class="text-[11px] text-gray-500 py-1">No tables</div>
          <button
            v-for="tb in tables"
            :key="tb.name"
            type="button"
            @click="$emit('select-table', tb.name)"
            class="w-full px-2 py-1 flex items-center justify-between text-left rounded text-[11px] hover:bg-gray-800/70 cursor-pointer"
            :class="selectedTable === tb.name ? 'bg-cyan-900/50 text-cyan-300 font-bold' : 'text-gray-300'"
          >
            <span class="truncate">{{ tb.name }}</span>
            <span class="text-[10px] text-gray-500 ml-1">{{ tb.rows_est }}</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  databases: { type: Array, default: () => [] },
  tables: { type: Array, default: () => [] },
  selectedDb: { type: String, default: '' },
  selectedTable: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  loadingTables: { type: Boolean, default: false },
  isOnline: { type: Boolean, default: true },
})
defineEmits(['refresh', 'select-db', 'select-table'])
</script>
