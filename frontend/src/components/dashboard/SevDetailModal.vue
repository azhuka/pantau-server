<template>
  <NocModal
    :open="isOpen"
    :title="modalTitle"
    :variant="modalVariant"
    size="xl"
    :close-label="t('btn_close') || 'Close'"
    @close="$emit('close')"
  >
    <template #icon>
      <span class="w-2.5 h-2.5 rounded-full shrink-0" :class="dotClass"></span>
    </template>

    <template #header-extra>
      <NocBadge :variant="badgeVariant">{{ filteredList.length }} {{ t('dash_kpi_total') || 'Incidents' }}</NocBadge>
      <input
        v-model="search"
        type="text"
        :placeholder="t('sdm_filter_placeholder')"
        class="bg-noc-void border border-noc-border focus:border-noc-accent text-noc-text text-xs rounded px-2.5 py-1 w-44 focus:outline-none"
      />
    </template>

    <div class="text-xs">
      <div v-if="filteredList.length === 0" class="py-12 text-center text-noc-muted font-mono">
        {{ t('sdm_empty') }}
      </div>

      <table v-else class="w-full text-left border-collapse font-mono">
        <thead class="sticky top-0 bg-noc-surface z-10 border-b border-noc-border text-noc-muted font-bold text-[11px]">
          <tr>
            <th class="py-2 px-3">{{ t('sdm_col_time') }}</th>
            <th class="py-2 px-3">{{ t('sdm_col_target') }}</th>
            <th class="py-2 px-3">{{ t('sdm_col_incident') }}</th>
            <th class="py-2 px-3 text-center w-24">{{ t('sdm_col_duration') }}</th>
            <th class="py-2 px-3 text-right w-24">{{ t('sdm_col_actions') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-noc-border/60">
          <tr v-for="p in paginatedList" :key="p.id" class="hover:bg-noc-card-hover/40 transition">
            <td class="py-2.5 px-3 text-noc-muted whitespace-nowrap cursor-help hover:text-noc-accent transition" :title="formatFullTime(p.started_at)">
              {{ formatTime(p.started_at) }}
            </td>
            <td class="py-2.5 px-3 whitespace-nowrap">
              <button
                v-if="p.probe_id && !p.server_id"
                @click="$emit('open-endpoint-history', p)"
                class="text-noc-accent hover:underline font-bold cursor-pointer"
                title="Open Endpoint History"
              >
                {{ p.hostname || p.probe_name || 'Endpoint' }}
              </button>
              <button
                v-else-if="p.server_id"
                @click="$emit('open-server', p.server_id)"
                class="text-noc-accent hover:underline font-bold cursor-pointer"
                :title="t('pdm_btn_open_workspace')"
              >
                {{ p.hostname || `Server #${p.server_id}` }}
              </button>
              <span v-else class="text-noc-sub font-bold">
                {{ p.hostname || p.probe_name || (p.network_device_id ? `Network Device #${p.network_device_id}` : 'Asset') }}
              </span>
            </td>
            <td class="py-2.5 px-3">
              <div class="text-noc-text font-medium leading-relaxed">
                {{ formatIncidentMessage(p, locale) }}
              </div>
              <div v-if="p.is_ignored" class="text-[11px] text-[var(--status-warn-text)] mt-0.5">
                ({{ t('sdm_ignored_by', { user: p.ignored_by || 'operator' }) }}{{ p.ignored_reason ? ': ' + p.ignored_reason : '' }})
              </div>
            </td>
            <td class="py-2.5 px-3 text-center whitespace-nowrap">
              <span class="font-mono font-bold text-[11px] text-noc-sub">
                {{ calcDuration(p.started_at) }}
              </span>
            </td>
            <td class="py-2.5 px-3 text-right whitespace-nowrap">
              <NocButton
                v-if="isViewer"
                size="icon"
                variant="secondary"
                :title="t('sdm_act_diagnose_tooltip')"
                :aria-label="t('sdm_act_diagnose')"
                @click="$emit('open-problem-detail', p)"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              </NocButton>
              <NocButton
                v-else
                size="icon"
                variant="secondary"
                :title="t('sdm_col_actions') || 'Actions'"
                aria-label="Actions"
                @click.stop="toggleActDropdown(p, $event)"
              >
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
              </NocButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <NocTablePagination
      v-model:page="currentPage"
      v-model:pageSize="pageSize"
      :total="filteredList.length"
      unitLabel="incidents"
      :pageSizeOptions="[10, 25, 50, 'all']"
    />

    <Teleport to="body">
      <div v-if="activeProb" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-elevated border border-noc-border-strong shadow-lg py-1 text-xs divide-y divide-noc-border select-none z-[9999]">
        <button type="button" @click="$emit('open-problem-detail', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-noc-accent hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_diagnose') }}</button>
        <button v-if="!activeProb.acknowledged_by" type="button" @click="$emit('ack-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-[var(--status-ok-text)] hover:bg-noc-card-hover cursor-pointer">{{ t('inc_btn_ack') }}</button>
        <button v-if="activeProb.is_ignored" type="button" @click="$emit('unignore-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-[var(--status-warn-text)] hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_unignore') }}</button>
        <button v-else type="button" @click="$emit('ignore-problem', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-noc-sub hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_ignore') }}</button>
      </div>
    </Teleport>
  </NocModal>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentDuration, isViewerUser, parseUtcDate } from '../../utils/formatters'
import NocTablePagination from '../common/NocTablePagination.vue'
import NocModal from '../common/NocModal.vue'
import NocButton from '../common/NocButton.vue'
import NocBadge from '../common/NocBadge.vue'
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

const TITLES = { high: 'sdm_title_high', average: 'sdm_title_average', danger: 'sdm_title_high', critical: 'sdm_title_average', warning: 'sdm_title_warning', info: 'sdm_title_info', ignored: 'sdm_title_ignored' }
const modalTitle = computed(() => t(TITLES[props.severity] || 'sdm_title_default'))

const DOTS = { high: 'bg-rose-500', average: 'bg-orange-500', danger: 'bg-rose-500', critical: 'bg-orange-500', warning: 'bg-amber-400', info: 'bg-sky-400', ignored: 'bg-slate-400' }
const dotClass = computed(() => DOTS[props.severity] || 'bg-slate-400')

const badgeVariant = computed(() => {
  if (props.severity === 'high' || props.severity === 'danger') return 'danger'
  if (props.severity === 'average' || props.severity === 'critical') return 'critical'
  if (props.severity === 'warning') return 'warning'
  if (props.severity === 'info') return 'info'
  return 'neutral'
})

const modalVariant = computed(() => {
  if (props.severity === 'high' || props.severity === 'danger') return 'danger'
  if (props.severity === 'warning') return 'warning'
  return 'default'
})

const filteredList = computed(() => {
  let list = props.problems || []
  const norm = (s) => {
    const v = (s || 'info').toLowerCase()
    if (v === 'danger') return 'high'
    if (v === 'critical') return 'average'
    return v
  }
  const target = norm(props.severity)
  if (props.severity === 'ignored') {
    list = list.filter(p => p.is_ignored)
  } else {
    list = list.filter(p => (p.is_active || !p.resolved_at) && !p.is_ignored && norm(p.severity) === target)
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
</script>
