<template>
  <div class="space-y-3">
    <!-- Active Incidents Triage Card -->
    <div class="noc-panel rounded-xl border border-gray-800 bg-noc-surface p-4 select-none space-y-3">
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-3 border-b border-gray-800/80">
        <div>
          <h3 class="text-sm font-bold text-gray-100 uppercase tracking-wider">
            {{ t('inc_active_title') }}
          </h3>
          <p class="text-[11px] text-gray-400 mt-0.5">{{ t('inc_active_subtitle') }}</p>
        </div>
      </div>

      <!-- Unified Filter Bar & Severity Triage Pills -->
      <ActiveIncidentsFilterBar
        :servers="servers"
        :pill-counts="pillCounts"
        v-model:serverId="selectedServerId"
        v-model:group="selectedGroup"
        v-model:severity="activeFilter"
        v-model:search="searchQuery"
        :filtered-count="filteredProblems.length"
        :total-count="problems.length"
        @reset="resetFilters"
      />

      <!-- Split-Pane Master-Detail (PagerDuty Style) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start pt-1">
        <!-- Left Pane: Incident List -->
        <div class="lg:col-span-5 space-y-2">
          <div v-if="paginatedProblems.length === 0" class="py-12 text-center text-xs text-gray-500 italic border border-noc-border rounded-xl bg-noc-void/40">
            {{ problems.length === 0 ? t('inc_empty_active') : t('inc_empty_filtered') }}
          </div>
          <div v-else class="space-y-1.5 max-h-[520px] overflow-y-auto custom-scrollbar pr-0.5">
            <button
              v-for="prob in paginatedProblems"
              :key="prob.id"
              type="button"
              @click="selectedProblemId = prob.id"
              class="w-full text-left p-2.5 rounded-lg border transition cursor-pointer block"
              :class="selectedProblem?.id === prob.id ? 'bg-cyan-950/35 border-cyan-500/70' : 'bg-noc-void/60 border-noc-border hover:border-noc-border-strong hover:bg-noc-surface/60'"
            >
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-1.5 min-w-0">
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-extrabold uppercase border shrink-0" :class="severityBadgeClass(prob.severity)">
                    {{ prob.severity === 'danger' ? 'high' : (prob.severity === 'critical' ? 'average' : prob.severity) }}
                  </span>
                  <span class="font-bold text-xs text-cyan-300 truncate">
                    {{ prob.hostname || prob.probe_name || (prob.server_id ? `Server #${prob.server_id}` : 'Endpoint') }}
                  </span>
                </div>
                <span class="text-[10px] font-mono text-noc-muted shrink-0">
                  {{ formatIncidentDuration(prob.started_at || prob.created_at, locale) }}
                </span>
              </div>

              <div class="mt-1.5 text-xs text-noc-text font-medium line-clamp-2 leading-snug">
                {{ formatIncidentMessage(prob, locale) }}
              </div>

              <div class="mt-2 pt-1.5 border-t border-noc-border/40 flex flex-wrap items-center justify-between gap-1.5 text-[10px] font-mono">
                <span class="text-noc-muted">{{ formatIncidentTime(prob.started_at || prob.created_at) }}</span>
                <div class="flex items-center gap-1">
                  <span v-if="prob.acknowledged_by" class="px-1.5 py-0.5 rounded font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                    {{ t('dash_badge_handled') }}
                  </span>
                  <span v-if="prob.is_ignored" class="px-1.5 py-0.5 rounded font-bold bg-gray-700/50 text-gray-300 border border-gray-600">
                    {{ t('inc_filter_ignored') }}
                  </span>
                  <span v-if="prob.auto_fix_status && !['skipped', 'succeeded'].includes(prob.auto_fix_status)" class="px-1.5 py-0.5 rounded font-bold border uppercase" :class="autoFixBadgeClass(prob.auto_fix_status)">
                    Auto-Fix: {{ prob.auto_fix_status }}
                  </span>
                </div>
              </div>
            </button>
          </div>

          <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="filteredProblems.length" unitLabel="incidents" :pageSizeOptions="[10, 25, 50, 100, 'all']" />
        </div>

        <!-- Right Pane: Triage Detail & Direct Actions -->
        <div class="lg:col-span-7">
          <IncidentDetailPane
            :problem="selectedProblem"
            :total-count="problems.length"
            :can-operate="canOperate"
            @ack="$emit('ack', $event)"
            @unignore="$emit('unignore', $event)"
            @open-ignore-modal="$emit('open-ignore-modal', $event)"
            @run-auto-fix="$emit('run-auto-fix', $event)"
            @open-workspace="$emit('open-workspace', $event)"
            @open-detail="$emit('open-detail', $event)"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useI18n } from '../../i18n'
import { formatIncidentTime, formatIncidentDuration, formatIncidentMessage, severityBadgeClass, isViewerUser, autoFixBadgeClass } from '../../utils/formatters'
import { matchesGroupFilter } from '../../utils/filterHelpers'
import NocTablePagination from '../common/NocTablePagination.vue'
import ActiveIncidentsFilterBar from './ActiveIncidentsFilterBar.vue'
import IncidentDetailPane from './IncidentDetailPane.vue'

const { t, locale } = useI18n()

const props = defineProps({
  problems: { type: Array, default: () => [] },
  servers: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

defineEmits(['ack', 'unignore', 'open-ignore-modal', 'run-auto-fix', 'open-workspace', 'open-detail'])

const selectedServerId = ref('')
const selectedGroup = ref('')
const activeFilter = ref('all')
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const selectedProblemId = ref(null)

watch([selectedServerId, selectedGroup, activeFilter, searchQuery], () => { currentPage.value = 1 })

function resetFilters() {
  selectedServerId.value = ''
  selectedGroup.value = ''
  activeFilter.value = 'all'
  searchQuery.value = ''
}

const canOperate = computed(() => !isViewerUser(props.currentUser))

const scopedProblems = computed(() => {
  return props.problems.filter(p => {
    if (selectedServerId.value && String(p.server_id) !== selectedServerId.value) return false
    if (!matchesGroupFilter(p.group_name, selectedGroup.value)) return false
    if (searchQuery.value.trim()) {
      const q = searchQuery.value.toLowerCase()
      const hay = `${p.hostname || ''} ${p.group_name || ''} ${p.message || ''} ${p.key || ''} ${p.tip || ''}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const pillCounts = computed(() => {
  const base = scopedProblems.value
  const norm = (s) => {
    const v = (s || 'info').toLowerCase()
    if (v === 'danger') return 'high'
    if (v === 'critical') return 'average'
    return v
  }
  const nonIgn = base.filter(p => !p.is_ignored)
  return {
    all: nonIgn.filter(p => norm(p.severity) !== 'info').length,
    high: nonIgn.filter(p => norm(p.severity) === 'high').length,
    average: nonIgn.filter(p => norm(p.severity) === 'average').length,
    warning: nonIgn.filter(p => norm(p.severity) === 'warning').length,
    info: nonIgn.filter(p => norm(p.severity) === 'info').length,
    ignored: base.filter(p => p.is_ignored && norm(p.severity) !== 'info').length,
  }
})

const filteredProblems = computed(() => {
  const norm = (s) => {
    const v = (s || 'info').toLowerCase()
    if (v === 'danger') return 'high'
    if (v === 'critical') return 'average'
    return v
  }
  return scopedProblems.value.filter(p => {
    const sev = norm(p.severity)
    if (activeFilter.value === 'ignored') return Boolean(p.is_ignored) && sev !== 'info'
    if (activeFilter.value === 'all') return !p.is_ignored && sev !== 'info'
    if (p.is_ignored) return false
    return sev === norm(activeFilter.value)
  })
})

const paginatedProblems = computed(() => {
  if (pageSize.value === 'all') return filteredProblems.value
  const limit = parseInt(pageSize.value, 10) || 10
  const start = (currentPage.value - 1) * limit
  return filteredProblems.value.slice(start, start + limit)
})

const selectedProblem = computed(() => {
  if (!paginatedProblems.value.length) return null
  return paginatedProblems.value.find(p => p.id === selectedProblemId.value) || paginatedProblems.value[0]
})

watch(paginatedProblems, (list) => {
  if (list.length && !list.some(p => p.id === selectedProblemId.value)) {
    selectedProblemId.value = list[0].id
  }
})
</script>
