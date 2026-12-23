<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4 select-none"
  >
    <div class="noc-panel rounded-lg max-w-4xl w-full max-h-[85vh] flex flex-col shadow-lg border" :class="cardBorderClass">

      <!-- Modal Header -->
      <div class="p-4 border-b border-gray-800 flex items-center justify-between shrink-0 bg-noc-surface">
        <div class="flex items-center gap-2.5">
          <span class="w-3 h-3 rounded-full shrink-0" :class="dotClass"></span>
          <h2 class="text-sm font-bold tracking-wider uppercase text-gray-200">
            {{ modalTitle }}
          </h2>
          <span class="text-xs px-2 py-0.5 rounded font-bold" :class="badgeClass">
            {{ filteredList.length }} {{ t('dash_kpi_total') || 'Incidents' }}
          </span>
        </div>

        <div class="flex items-center gap-2">
          <input
            v-model="search"
            type="text"
            :placeholder="t('sdm_filter_placeholder')"
            class="bg-noc-card border border-gray-700 focus:border-cyan-400 text-gray-200 text-xs rounded px-2.5 py-1 w-48 focus:outline-none"
          />
          <button
            @click="$emit('close')"
            class="p-1 rounded hover:bg-gray-800 text-gray-400 hover:text-white transition cursor-pointer"
            :title="t('btn_close') || 'Close'"
            :aria-label="t('btn_close') || 'Close'"
          >
            <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>

      <!-- Modal Body (Table) -->
      <div class="p-4 overflow-y-auto flex-1 text-xs">
        <div v-if="filteredList.length === 0" class="py-12 text-center text-gray-500 font-mono">
          {{ t('sdm_empty') }}
        </div>

        <table v-else class="w-full text-left border-collapse font-mono">
          <thead class="sticky top-0 bg-noc-surface z-10 border-b border-gray-800 text-gray-400 font-bold text-[11px]">
            <tr>
              <th class="py-2 px-3">{{ t('sdm_col_time') }}</th>
              <th class="py-2 px-3">{{ t('sdm_col_target') }}</th>
              <th class="py-2 px-3">{{ t('sdm_col_incident') }}</th>
              <th class="py-2 px-3 text-center w-24">{{ t('sdm_col_duration') }}</th>
              <th class="py-2 px-3 text-right w-24">{{ t('sdm_col_actions') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-800/60">
            <tr v-for="p in paginatedList" :key="p.id" class="hover:bg-cyan-950/20 transition">
              <td class="py-2.5 px-3 text-gray-400 whitespace-nowrap cursor-help hover:text-cyan-300 transition" :title="formatFullTime(p.started_at)">
                {{ formatTime(p.started_at) }}
              </td>
              <td class="py-2.5 px-3 whitespace-nowrap">
                <button
                  v-if="p.probe_id && !p.server_id"
                  @click="$emit('open-endpoint-history', p)"
                  class="text-cyan-400 hover:text-cyan-300 font-bold hover:underline cursor-pointer"
                  title="Open Endpoint History"
                >
                  {{ p.hostname || p.probe_name || 'Endpoint' }}
                </button>
                <button
                  v-else-if="p.server_id"
                  @click="$emit('open-server', p.server_id)"
                  class="text-cyan-400 hover:text-cyan-300 font-bold hover:underline cursor-pointer"
                  :title="t('pdm_btn_open_workspace')"
                >
                  {{ p.hostname || `Server #${p.server_id}` }}
                </button>
                <span v-else class="text-gray-300 font-bold">
                  {{ p.hostname || p.probe_name || (p.network_device_id ? `Network Device #${p.network_device_id}` : 'Asset') }}
                </span>
              </td>
              <td class="py-2.5 px-3">
                <div class="text-gray-200 font-medium leading-relaxed">
                  {{ formatIncidentMessage(p, locale) }}
                </div>
                <div v-if="p.is_ignored" class="text-[11px] text-amber-400/90 mt-0.5">
                  ({{ t('sdm_ignored_by', { user: p.ignored_by || 'operator' }) }}{{ p.ignored_reason ? ': ' + p.ignored_reason : '' }})
                </div>
              </td>
              <td class="py-2.5 px-3 text-center whitespace-nowrap">
                <span class="px-2 py-0.5 rounded bg-gray-900 border border-gray-700/80 font-mono font-bold text-[11px] text-gray-300">
                  {{ calcDuration(p.started_at) }}
                </span>
              </td>
              <td class="py-2.5 px-3 text-right whitespace-nowrap">
                <button
                  v-if="isViewer"
                  @click="$emit('open-problem-detail', p)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 inline-flex items-center justify-center rounded-[4px] bg-cyan-950/80 text-cyan-400 border border-cyan-800/80 hover:bg-cyan-800 hover:text-white transition cursor-pointer"
                  :title="t('sdm_act_diagnose_tooltip')"
                  :aria-label="t('sdm_act_diagnose')"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                </button>
                <button
                  v-else
                  type="button"
                  @click.stop="toggleActDropdown(p, $event)"
                  class="w-[26px] h-[26px] min-w-[26px] p-0 inline-flex items-center justify-center rounded-[4px] bg-noc-card hover:bg-cyan-950/60 text-cyan-300 border border-gray-700 hover:border-cyan-500 transition cursor-pointer select-none"
                  :title="t('sdm_col_actions') || 'Actions'"
                  aria-label="Actions"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Universal Table Pagination Bar (Hidden if <= 10 items) -->
      <NocTablePagination
        v-model:page="currentPage"
        v-model:pageSize="pageSize"
        :total="filteredList.length"
        unitLabel="incidents"
        :pageSizeOptions="[10, 25, 50, 'all']"
      />
      <Teleport to="body">
        <div v-if="activeProb" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-card border border-cyan-800/80 shadow-lg py-1 text-xs divide-y divide-gray-800 select-none z-[9999]">
          <button type="button" @click="$emit('open-problem-detail', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-cyan-300 hover:bg-cyan-950/70 cursor-pointer">{{ t('sdm_act_diagnose') }}</button>
          <button v-if="!activeProb.acknowledged_by" type="button" @click="$emit('ack-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-emerald-300 hover:bg-emerald-950/50 cursor-pointer">{{ t('inc_btn_ack') }}</button>
          <button v-if="activeProb.is_ignored" type="button" @click="$emit('unignore-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-amber-300 hover:bg-amber-950/50 cursor-pointer">{{ t('sdm_act_unignore') }}</button>
          <button v-else type="button" @click="$emit('ignore-problem', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-gray-300 hover:bg-gray-800 cursor-pointer">{{ t('sdm_act_ignore') }}</button>
        </div>
      </Teleport>
    </div>
  </div>
</template>

<script setup>
import { useModalEsc } from '../../utils/useModalEsc'
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentDuration, isViewerUser, parseUtcDate } from '../../utils/formatters'
import NocTablePagination from '../common/NocTablePagination.vue'
import { useFloatingDropdown } from '../../utils/useFloatingDropdown'

const { t, locale } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  severity: { type: String, default: 'danger' },
  problems: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['close', 'open-problem-detail', 'open-server', 'open-endpoint-history', 'unignore-problem', 'ignore-problem', 'ack-problem'])

const isViewer = computed(() => isViewerUser(props.currentUser))

const search = ref('')
const currentPage = ref(1)
const pageSize = ref(10)

watch([search, () => props.severity], () => {
  currentPage.value = 1
})

watch(() => props.isOpen, (open) => {
  if (open) {
    search.value = ''
    currentPage.value = 1
  }
})

const TITLES = { danger: 'sdm_title_danger', critical: 'sdm_title_critical', warning: 'sdm_title_warning', info: 'sdm_title_info', ignored: 'sdm_title_ignored' }
const modalTitle = computed(() => t(TITLES[props.severity] || 'sdm_title_default'))

const DOTS = { danger: 'bg-rose-500', critical: 'bg-orange-500', warning: 'bg-amber-400', info: 'bg-sky-400', ignored: 'bg-slate-400' }
const dotClass = computed(() => DOTS[props.severity] || 'bg-gray-400')

const BADGES = { danger: 'bg-rose-950/90 text-rose-300 border border-rose-600/80', critical: 'bg-orange-950/90 text-orange-300 border border-orange-600/80', warning: 'bg-amber-950/90 text-amber-300 border border-amber-600/80', info: 'bg-sky-950/90 text-sky-300 border border-sky-600/80', ignored: 'bg-slate-900 text-slate-300 border border-slate-700' }
const badgeClass = computed(() => BADGES[props.severity] || 'bg-gray-900 text-gray-300 border border-gray-700')

const BORDERS = { danger: 'border-rose-500/50', critical: 'border-orange-500/50', warning: 'border-amber-500/50', info: 'border-cyan-500/50', ignored: 'border-slate-500/50' }
const cardBorderClass = computed(() => BORDERS[props.severity] || 'border-gray-700')

const filteredList = computed(() => {
  let list = props.problems || []
  if (props.severity === 'ignored') {
    list = list.filter(p => p.is_ignored)
  } else {
    list = list.filter(p => (p.is_active || !p.resolved_at) && !p.is_ignored && (
      p.severity === props.severity ||
      (props.severity === 'critical' && p.severity === 'average') ||
      (props.severity === 'info' && (!p.severity || p.severity === 'info'))
    ))
  }
  if (!search.value) return list
  const q = search.value.toLowerCase()
  return list.filter(p =>
    (formatIncidentMessage(p, locale) || p.message || '').toLowerCase().includes(q) ||
    (p.hostname || '').toLowerCase().includes(q)
  )
})

const paginatedList = computed(() => {
  if (pageSize.value === 'all') return filteredList.value
  const limit = parseInt(pageSize.value, 10) || 10
  const start = (currentPage.value - 1) * limit
  return filteredList.value.slice(start, start + limit)
})

function formatTime(isoStr) {
  if (!isoStr) return '-'
  const d = parseUtcDate(isoStr)
  return Number.isNaN(d.getTime()) ? isoStr : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function formatFullTime(isoStr) {
  if (!isoStr) return '-'
  try {
    const d = parseUtcDate(isoStr)
    return Number.isNaN(d.getTime()) ? isoStr : d.toLocaleString()
  } catch { return isoStr }
}

function calcDuration(startedAt) {
  return formatIncidentDuration(startedAt, locale)
}
const { activeItem: activeProb, dropdownStyle, toggle: toggleActDropdown, close: closeActDropdown } = useFloatingDropdown(140, 168)
useModalEsc(() => props.isOpen, () => emit('close'))
</script>
