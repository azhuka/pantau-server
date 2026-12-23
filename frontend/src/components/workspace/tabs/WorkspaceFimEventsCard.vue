<script setup>
import { useI18n } from '../../../i18n'
import NocTablePagination from '../../common/NocTablePagination.vue'

const { t } = useI18n()

defineProps({
  paginatedEvents: { type: Array, default: () => [] },
  filteredEventsTotal: { type: Number, default: 0 },
  eventFilter: { type: String, default: 'all' },
  eventFilters: { type: Array, default: () => [] },
  unackCount: { type: Number, default: 0 },
  eventsPage: { type: Number, default: 1 },
  eventsPageSize: { type: [Number, String], default: 10 },
  isOnline: { type: Boolean, default: true },
  isViewer: { type: Boolean, default: false },
  formatTs: { type: Function, required: true },
})

const emit = defineEmits([
  'update:eventFilter',
  'update:eventsPage',
  'update:eventsPageSize',
  'ack-all',
  'open-event-menu',
])
</script>

<template>
  <div class="noc-panel rounded-xl p-4 space-y-3">
    <div class="flex items-center justify-between flex-wrap gap-2 pb-2 border-b border-cyan-500/20">
      <div>
        <h3 class="text-xs font-bold text-cyan-300 uppercase tracking-wider">Change History</h3>
        <p class="text-[11px] text-gray-400">Recent file changes, permission updates, and missing baselines</p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <div class="inline-flex bg-noc-void border border-cyan-900/50 rounded p-0.5 text-[11px]">
          <button v-for="f in eventFilters" :key="f.id" type="button" @click="emit('update:eventFilter', f.id)" class="px-2.5 py-1 rounded transition cursor-pointer" :class="eventFilter === f.id ? 'bg-cyan-950 text-cyan-300 font-bold' : 'text-gray-400 hover:text-white'">
            {{ f.label }}
          </button>
        </div>
        <button
          v-if="!isViewer && unackCount > 0"
          type="button"
          @click="emit('ack-all')"
          class="px-2.5 py-1 rounded bg-emerald-950/70 hover:bg-emerald-900 border border-emerald-700/60 text-emerald-300 text-[11px] font-bold cursor-pointer transition"
        >
          Acknowledge All ({{ unackCount }})
        </button>
      </div>
    </div>

    <div v-if="paginatedEvents.length === 0" class="text-xs text-gray-400 py-6 text-center">
      {{ t('fim_empty_desc') }}
    </div>
    <div v-else class="overflow-x-auto max-h-[320px]">
      <table class="w-full text-left text-xs border-collapse">
        <thead class="sticky top-0 bg-noc-surface z-10 border-b border-cyan-500/20 text-gray-400 font-bold tracking-wider">
          <tr>
            <th class="py-2 px-3">{{ t('th_time') }}</th>
            <th class="py-2 px-3">{{ t('fim_col_path') }}</th>
            <th class="py-2 px-3">{{ t('fim_col_event') }}</th>
            <th class="py-2 px-3 text-center">{{ t('fim_col_severity') }}</th>
            <th class="py-2 px-3 text-center">{{ t('fim_col_status') }}</th>
            <th class="py-2 px-3">{{ t('fim_col_details') }}</th>
            <th class="py-2 px-3 text-center">{{ t('col_actions') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40">
          <tr v-for="(ev, idx) in paginatedEvents" :key="ev.id || idx" class="hover:bg-cyan-950/20">
            <td class="py-2 px-3 text-gray-400 whitespace-nowrap text-[11px]">{{ formatTs(ev.detected_at) }}</td>
            <td class="py-2 px-3 text-cyan-300 font-semibold whitespace-nowrap">{{ ev.path }}</td>
            <td class="py-2 px-3 text-gray-200 whitespace-nowrap">{{ ev.event_type }}</td>
            <td class="py-2 px-3 text-center">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase" :class="ev.severity === 'critical' || ev.severity === 'danger' ? 'bg-rose-950 text-rose-300 border border-rose-800' : 'bg-amber-950 text-amber-300 border border-amber-800'">
                {{ ev.severity || 'warning' }}
              </span>
            </td>
            <td class="py-2 px-3 text-center">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-bold" :class="ev.acknowledged ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-amber-950 text-amber-300 border border-amber-800'">
                {{ ev.acknowledged ? 'ACK' : 'NEW' }}
              </span>
            </td>
            <td class="py-2 px-3 text-gray-400 truncate max-w-xs" :title="ev.details || ''">{{ ev.details || '-' }}</td>
            <td class="py-2 px-3 text-center">
              <button
                v-if="isViewer"
                type="button"
                disabled
                class="w-[26px] h-[26px] min-w-[26px] rounded bg-gray-900 border border-gray-700 text-gray-500 opacity-40 cursor-not-allowed inline-flex items-center justify-center"
                title="Read-only role: FIM actions are disabled"
               aria-label="Read-only role: FIM actions are disabled">
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
              </button>
              <button
                v-else
                type="button"
                @click.stop="emit('open-event-menu', ev, $event)"
                class="w-[26px] h-[26px] min-w-[26px] p-0 rounded bg-gray-900 hover:bg-cyan-950 border border-gray-700 hover:border-cyan-600/50 text-gray-300 hover:text-cyan-300 transition cursor-pointer inline-flex items-center justify-center"
                title="FIM event actions"
                aria-label="Actions"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <NocTablePagination
      :page="eventsPage"
      :pageSize="eventsPageSize"
      @update:page="emit('update:eventsPage', $event)"
      @update:pageSize="emit('update:eventsPageSize', $event)"
      :total="filteredEventsTotal"
      unitLabel="events"
      :pageSizeOptions="[10, 25, 50, 'all']"
    />
  </div>
</template>
