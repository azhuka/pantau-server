<template>
  <Teleport to="body">
    <div
      v-if="isOpen"
      ref="panelRef"
      role="dialog"
      aria-modal="false"
      :aria-label="panelTitle"
      :style="popoverStyle"
      class="fixed z-[9500] bg-noc-surface border rounded-md shadow-2xl overflow-hidden flex flex-col"
      :class="meta.panelBorderClass"
    >
      <div class="flex items-center justify-between gap-2 px-3 py-1.5 border-b border-noc-border bg-noc-elevated/95 shrink-0">
        <div class="flex items-center gap-1.5 min-w-0">
          <span class="w-2 h-2 rounded-full shrink-0" :class="meta.dotClass" aria-hidden="true"></span>
          <h2 class="text-[11px] font-bold uppercase tracking-wider text-noc-text truncate">{{ panelTitle }}</h2>
          <NocBadge :variant="meta.badgeVariant">{{ filteredList.length }}</NocBadge>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <input
            v-model="search"
            type="text"
            :placeholder="t('sdm_filter_placeholder')"
            class="bg-noc-void border border-noc-border focus:border-noc-accent text-noc-text text-[11px] rounded px-2 py-0.5 w-36 focus:outline-none"
          />
          <button
            type="button"
            class="w-6 h-6 inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
            :title="t('btn_close')"
            :aria-label="t('btn_close')"
            @click="$emit('close')"
          >
            <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
      </div>

      <div class="text-[11px] overflow-auto max-h-[48vh]">
        <div v-if="filteredList.length === 0" class="py-6 text-center text-noc-muted font-mono">
          {{ t('sdm_empty') }}
        </div>

        <table v-else class="w-full text-left border-collapse font-mono">
          <thead class="sticky top-0 bg-noc-surface z-10 border-b border-noc-border text-noc-muted font-bold text-[10px] uppercase tracking-wider">
            <tr>
              <th class="py-1.5 px-2 whitespace-nowrap">{{ t('sdm_col_time') }}</th>
              <th class="py-1.5 px-2 whitespace-nowrap">{{ t('sdm_col_target') }}</th>
              <th class="py-1.5 px-2">{{ t('sdm_col_incident') }}</th>
              <th class="py-1.5 px-2 text-right whitespace-nowrap">{{ t('sdm_col_duration') }}</th>
              <th class="py-1.5 px-2 text-right whitespace-nowrap">{{ t('sdm_col_actions') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/50">
            <tr v-for="p in paginatedList" :key="p.id" class="hover:bg-noc-card-hover/40 transition">
              <td class="py-1 px-2 text-noc-muted whitespace-nowrap cursor-help hover:text-noc-accent transition" :title="formatFullTime(p.started_at)">
                {{ formatTime(p.started_at) }}
              </td>
              <td class="py-1 px-2 whitespace-nowrap">
                <button
                  v-if="p.probe_id && !p.server_id"
                  type="button"
                  @click="$emit('open-endpoint-history', p)"
                  class="text-noc-accent hover:underline font-semibold cursor-pointer"
                  title="Open Endpoint History"
                >
                  {{ p.hostname || p.probe_name || 'Endpoint' }}
                </button>
                <button
                  v-else-if="p.server_id"
                  type="button"
                  @click="$emit('open-server', p.server_id)"
                  class="text-noc-accent hover:underline font-semibold cursor-pointer"
                  :title="t('pdm_btn_open_workspace')"
                >
                  {{ p.hostname || `Server #${p.server_id}` }}
                </button>
                <span v-else class="text-noc-sub font-semibold">
                  {{ p.hostname || p.probe_name || (p.network_device_id ? `Network Device #${p.network_device_id}` : 'Asset') }}
                </span>
              </td>
              <td class="py-1 px-2 leading-snug">
                <div class="text-noc-text">{{ formatIncidentMessage(p, locale) }}</div>
                <div v-if="p.is_ignored" class="text-[10px] text-[var(--status-warn-text)]">
                  ({{ t('sdm_ignored_by', { user: p.ignored_by || 'operator' }) }}{{ p.ignored_reason ? ': ' + p.ignored_reason : '' }})
                </div>
              </td>
              <td class="py-1 px-2 text-right whitespace-nowrap text-noc-sub font-semibold">
                {{ formatIncidentDuration(p.started_at, locale) }}
              </td>
              <td class="py-1 px-2 text-right whitespace-nowrap">
                <button
                  v-if="isViewer"
                  type="button"
                  class="w-[22px] h-[22px] inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
                  :title="t('sdm_act_diagnose_tooltip')"
                  :aria-label="t('sdm_act_diagnose')"
                  @click="$emit('open-problem-detail', p)"
                >
                  <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                </button>
                <button
                  v-else
                  type="button"
                  class="w-[22px] h-[22px] inline-flex items-center justify-center rounded border border-noc-border bg-noc-void text-noc-muted hover:text-noc-text hover:border-noc-border-strong transition cursor-pointer"
                  :title="t('sdm_col_actions')"
                  aria-label="Actions"
                  @click.stop="toggleActDropdown(p, $event)"
                >
                  <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <NocTablePagination
        v-if="filteredList.length > 10"
        v-model:page="currentPage"
        v-model:pageSize="pageSize"
        :total="filteredList.length"
        unitLabel="items"
        :pageSizeOptions="[10, 25, 50, 'all']"
      />
    </div>

    <div v-if="isOpen && activeProb" @click.stop :style="dropdownStyle" class="rounded-lg bg-noc-elevated border border-noc-border-strong shadow-lg py-1 text-xs divide-y divide-noc-border select-none z-[9999]">
      <button type="button" @click="$emit('open-problem-detail', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-noc-accent hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_diagnose') }}</button>
      <button v-if="!activeProb.acknowledged_by" type="button" @click="$emit('ack-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-[var(--status-ok-text)] hover:bg-noc-card-hover cursor-pointer">{{ t('inc_btn_ack') }}</button>
      <button v-if="activeProb.is_ignored" type="button" @click="$emit('unignore-problem', activeProb.id); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-[var(--status-warn-text)] hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_unignore') }}</button>
      <button v-else type="button" @click="$emit('ignore-problem', activeProb); closeActDropdown()" class="w-full px-3 py-1.5 text-left text-noc-sub hover:bg-noc-card-hover cursor-pointer">{{ t('sdm_act_ignore') }}</button>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentMessage, formatIncidentDuration, isViewerUser, parseUtcDate } from '../../utils/formatters'
import { SEVERITY_META, normalizeSeverity } from '../../utils/severity'
import NocTablePagination from '../common/NocTablePagination.vue'
import NocBadge from '../common/NocBadge.vue'
import { useFloatingDropdown } from '../../utils/useFloatingDropdown'

const { t, locale } = useI18n()

const props = defineProps({
  isOpen: Boolean,
  severity: { type: String, default: 'high' },
  anchorRect: { type: Object, default: null },
  problems: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null },
})

defineEmits(['close', 'open-problem-detail', 'open-server', 'open-endpoint-history', 'unignore-problem', 'ignore-problem', 'ack-problem'])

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

const popoverStyle = computed(() => {
  const vw = typeof window !== 'undefined' ? window.innerWidth : 1280
  const vh = typeof window !== 'undefined' ? window.innerHeight : 800
  const width = Math.min(640, Math.max(320, vw - 24))
  const rect = props.anchorRect
  let top = 160
  let left = Math.max(12, (vw - width) / 2)
  if (rect) {
    top = Math.min(vh - 200, Math.max(12, rect.bottom + 6))
    left = Math.min(vw - width - 12, Math.max(12, rect.right - width))
  }
  return {
    top: `${Math.round(top)}px`,
    left: `${Math.round(left)}px`,
    width: `${Math.round(width)}px`,
  }
})

const normalizedKey = computed(() => {
  if (props.severity === 'ignored') return 'ignored'
  return normalizeSeverity(props.severity)
})

const meta = computed(() => SEVERITY_META[normalizedKey.value] || SEVERITY_META.info)
const panelTitle = computed(() => t(meta.value.titleKey || 'sdm_title_default'))

const filteredList = computed(() => {
  let list = props.problems || []
  const target = normalizedKey.value
  if (target === 'ignored') {
    list = list.filter(p => p.is_ignored)
  } else {
    list = list.filter(p => (p.is_active || !p.resolved_at) && !p.is_ignored && normalizeSeverity(p.severity) === target)
  }
  if (!search.value.trim()) return list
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
  const d = parseUtcDate(isoStr)
  return Number.isNaN(d.getTime()) ? isoStr : d.toLocaleString()
}

const {
  activeItem: activeProb,
  dropdownStyle,
  toggle: toggleActDropdown,
  close: closeActDropdown,
} = useFloatingDropdown(132, 148)

watch(() => props.isOpen, (open) => {
  if (!open) closeActDropdown()
})
</script>
