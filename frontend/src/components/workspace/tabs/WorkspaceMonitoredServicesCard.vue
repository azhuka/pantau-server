<script setup>
import { useI18n } from '../../../i18n'

const { t } = useI18n()

defineProps({
  monitoredServices: { type: Array, default: () => [] },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  canManage: { type: Boolean, default: true },
  showAddForm: { type: Boolean, default: false },
  adding: { type: Boolean, default: false },
  addForm: { type: Object, required: true },
  staleCount: { type: Number, default: 0 },
  cleaning: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:showAddForm',
  'submit-add',
  'clean-stale',
  'select-history',
  'open-menu',
])
</script>

<template>
  <div class="noc-panel rounded-xl p-4 space-y-3">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <h3 class="text-xs font-bold text-gray-100 uppercase tracking-wider">Monitored Services</h3>
        <p class="text-[11px] text-gray-400">Tracked services and ports</p>
      </div>
      <div v-if="canManage && !isViewer" class="flex items-center gap-2">
        <button
          type="button"
          :disabled="!isOnline || staleCount === 0 || cleaning"
          @click="emit('clean-stale')"
          class="px-2.5 py-1 rounded text-[11px] font-bold bg-amber-950/60 hover:bg-amber-900/70 text-amber-300 border border-amber-700/50 transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed inline-flex items-center gap-1.5"
          :title="!isOnline ? 'Server offline: cleanup disabled' : (staleCount === 0 ? 'No stale services to clean' : `Clean ${staleCount} stale service record(s) from Pantau Server`)"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
          <span>{{ staleCount > 0 ? `Clean (${staleCount})` : 'Clean' }}</span>
        </button>
        <button
          type="button"
          :disabled="!isOnline"
          @click="emit('update:showAddForm', !showAddForm)"
          class="px-2.5 py-1 rounded text-[11px] font-bold bg-cyan-950 hover:bg-cyan-900 text-cyan-300 border border-cyan-600/50 transition cursor-pointer disabled:opacity-[0.38] disabled:cursor-not-allowed inline-flex items-center gap-1.5"
          :title="isOnline ? 'Add service or port to monitoring' : 'Server offline: action disabled'"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          <span>Monitor Service</span>
        </button>
      </div>
    </div>

    <!-- Inline Add Monitored Service Form -->
    <form v-if="showAddForm" @submit.prevent="emit('submit-add')" class="grid grid-cols-1 sm:grid-cols-4 gap-2 p-3 rounded-lg bg-noc-void border border-cyan-800/50 text-xs">
      <input v-model="addForm.service_name" type="text" required placeholder="Service name (e.g. nginx)" class="px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 focus:border-cyan-500 outline-none" />
      <input v-model.number="addForm.port" type="number" min="1" max="65535" required placeholder="Port (e.g. 80)" class="px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 focus:border-cyan-500 outline-none" />
      <input v-model="addForm.process_name" type="text" placeholder="Process / unit (optional)" class="px-2.5 py-1.5 rounded bg-gray-900 border border-gray-700 text-gray-100 focus:border-cyan-500 outline-none" />
      <div class="flex items-center gap-1.5">
        <button type="submit" :disabled="adding" :title="adding ? 'Registering monitored service...' : 'Save monitored service'" class="flex-1 px-3 py-1.5 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-bold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">Save</button>
        <button type="button" @click="emit('update:showAddForm', false)" class="px-2.5 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 cursor-pointer">Cancel</button>
      </div>
    </form>

    <div v-if="(monitoredServices || []).length === 0" class="py-5 text-center text-xs text-gray-500 italic">
      No monitored services. Add one above or from the Ports tab.
    </div>
    <div v-else class="overflow-x-auto">
      <table class="w-full text-left text-xs border-collapse">
        <thead class="bg-noc-surface border-b border-cyan-500/20 text-gray-400 font-bold tracking-wider">
          <tr>
            <th class="py-2 px-3">{{ t('ws_col_service_short') }}</th>
            <th class="py-2 px-3 text-center">{{ t('ws_col_port') }}</th>
            <th class="py-2 px-3">{{ t('ws_col_process') }}</th>
            <th class="py-2 px-3 text-center">{{ t('col_status') }}</th>
            <th class="py-2 px-3 text-center">{{ t('ws_col_connections') }}</th>
            <th class="py-2 px-3 text-center">{{ t('ws_col_response_ms') }}</th>
            <th class="py-2 px-3">{{ t('ws_col_info') }}</th>
            <th class="py-2 px-3 text-center">{{ t('ws_col_uptime_24h') }}</th>
            <th class="py-2 px-3 text-center">{{ t('col_actions') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40">
          <tr v-for="ms in monitoredServices" :key="ms.id" class="hover:bg-cyan-950/20">
            <td class="py-2 px-3 font-bold">
              <div class="inline-flex items-center gap-1.5 flex-wrap">
                <button type="button" @click="emit('select-history', ms)" class="text-cyan-300 hover:text-cyan-200 hover:underline cursor-pointer inline-flex items-center gap-1" title="View service uptime & latency history">
                  <span>{{ ms.service_name }}</span>
                </button>
                <span v-if="ms.is_stale" class="px-1.5 py-0.5 rounded text-[9px] uppercase font-bold bg-amber-950/70 text-amber-300 border border-amber-700/60" title="No new metrics reported for 15+ minutes while host is online">STALE</span>
                <span v-if="ms.is_ignored" class="px-1.5 py-0.5 rounded text-[9px] uppercase font-bold bg-slate-800 text-slate-300 border border-slate-600/60" :title="ms.ignored_reason || 'Alerts ignored'">IGNORED</span>
              </div>
            </td>
            <td class="py-2 px-3 text-center text-gray-300">{{ ms.port || '-' }}</td>
            <td class="py-2 px-3 text-gray-400">{{ ms.process_name || '-' }}</td>
            <td class="py-2 px-3 text-center">
              <span class="px-2 py-0.5 rounded text-[10px] uppercase font-bold" :class="ms.status === 'up' ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : (ms.status === 'stopped' || ms.status === 'offline' ? 'bg-slate-800 text-slate-300 border border-slate-600' : (ms.is_ignored ? 'bg-gray-800 text-gray-400' : 'bg-rose-950 text-rose-300 border border-rose-800'))">
                {{ ms.status === 'oom_killed' ? 'OOM KILLED' : (ms.status || 'unknown') }}
              </span>
            </td>
            <td class="py-2 px-3 text-center text-gray-300">{{ ms.connections ?? 0 }}</td>
            <td class="py-2 px-3 text-center text-gray-300">{{ ms.response_time_ms !== null && ms.response_time_ms !== undefined ? ms.response_time_ms : '-' }}</td>
            <td class="py-2 px-3 text-gray-400 truncate max-w-[240px]" :title="ms.is_stale ? 'Stale record — click Clean to remove' : (ms.health_message || '')">
              <span v-if="ms.is_stale" class="text-amber-300/90">Stale record — click Clean to remove</span>
              <span v-else>{{ ms.health_message || '-' }}</span>
            </td>
            <td class="py-2 px-3 text-center font-semibold" :class="ms.uptime_24h >= 99 ? 'text-emerald-400' : (ms.uptime_24h >= 95 ? 'text-amber-400' : 'text-rose-400')">
              {{ ms.uptime_24h !== null && ms.uptime_24h !== undefined ? `${ms.uptime_24h}%` : '-' }}
            </td>
            <td class="py-2 px-3 text-center">
              <button
                v-if="isViewer || !canManage"
                type="button"
                @click="emit('select-history', ms)"
                class="w-[26px] h-[26px] min-w-[26px] rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 text-gray-300 inline-flex items-center justify-center cursor-pointer"
                :title="`View history for ${ms.service_name}`"
               :aria-label="`View history for ${ms.service_name}`">
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
              </button>
              <button
                v-else
                type="button"
                @click.stop="emit('open-menu', 'monitored', ms, $event)"
                class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer inline-flex items-center justify-center"
                :title="`Actions for ${ms.service_name}`"
                aria-label="Actions"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
