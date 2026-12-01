<template>
  <div class="space-y-4">
    <DashboardKpiBanner
      :total-servers="servers.length"
      :up-count="upCount"
      :down-count="downCount"
      :active-total="activeProblems.length"
      :danger-count="dangerCount"
      :critical-count="criticalCount"
      :warn-count="warnCount"
      :info-count="infoCount"
      :ignored-count="ignoredCount"
      :incident-dot-class="incidentDotClass"
      @nav="$emit('nav', $event)"
      @open-sev="openSevModal"
    />

    <DashboardIncidentsPanel
      :active-problems="activeProblems"
      :server-count="servers.length"
      :incident-dot-class="incidentDotClass"
      :incident-badge-class="incidentBadgeClass"
      @nav="$emit('nav', $event)"
      @open-detail="openProblemDetail"
    />

    <div id="dash-assets-card" class="hud-tactical-card rounded-xl overflow-hidden shadow-lg mb-8">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>

      <DashboardAssetsToolbar
        v-model:asset-view-mode="assetViewMode"
        v-model:table-density="tableDensity"
        v-model:selected-group="selectedGroup"
        v-model:asset-filter="assetFilter"
        :group-meta="groupMeta"
        @toggle-kiosk="toggleKioskMode"
        @reset-filters="selectedGroup = ''; assetFilter = ''"
      />

      <DashboardAssetsTable
        v-if="assetViewMode === 'table'"
        :servers="filteredServers"
        :table-density="tableDensity"
        @sort="setSort"
        @inspect-node="$emit('inspect-node', $event)"
      />

      <DashboardAssetGrid
        v-else
        :servers="filteredServers"
        @inspect-node="$emit('inspect-node', $event)"
      />
    </div>

    <SevDetailModal
      :is-open="showSevModal"
      :severity="activeSev"
      :problems="problems"
      :current-user="currentUser"
      @close="showSevModal = false"
      @open-problem-detail="openProblemDetail"
      @open-server="openHostFromModal"
      @open-endpoint-history="openEndpointHistoryFromModal"
      @unignore-problem="unignoreProblem"
      @ignore-problem="openIgnoreDialog"
      @ack-problem="handleProblemAck"
    />

    <ProblemDetailModal
      :is-open="showProblemDetailModal"
      :problem="selectedProblem"
      :current-user="currentUser"
      @close="showProblemDetailModal = false"
      @open-server="openHostFromModal"
      @open-endpoint-history="openEndpointHistoryFromModal"
      @ignore-problem="openIgnoreDialog"
      @terminate-ssh="terminateSshSession"
      @ack-problem="handleProblemAck"
    />

    <EndpointHistoryModal :probe="historyProbe" @close="historyProbe = null" />

    <IgnoreProblemModal
      :is-open="showIgnoreModal"
      :problem="problemToIgnore"
      :current-user="currentUser"
      @close="showIgnoreModal = false"
      @ignored="handleIgnored"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import SevDetailModal from './SevDetailModal.vue'
import DashboardKpiBanner from './DashboardKpiBanner.vue'
import DashboardIncidentsPanel from './DashboardIncidentsPanel.vue'
import DashboardAssetsToolbar from './DashboardAssetsToolbar.vue'
import DashboardAssetGrid from './DashboardAssetGrid.vue'
import DashboardAssetsTable from './DashboardAssetsTable.vue'
import ProblemDetailModal from './ProblemDetailModal.vue'
import IgnoreProblemModal from './IgnoreProblemModal.vue'
import EndpointHistoryModal from '../assets/modals/EndpointHistoryModal.vue'
import { extractGroupOptions, matchesGroupFilter, buildAssetSearchHaystack } from '../../utils/filterHelpers'
import { useDashboardIncidents } from '../../utils/useDashboardIncidents'

const props = defineProps({
  servers: { type: Array, default: () => [] },
  problems: { type: Array, default: () => [] },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['inspect-node', 'nav', 'refresh-problems'])
const { t } = useI18n()

const {
  showSevModal, activeSev, showProblemDetailModal, selectedProblem, historyProbe,
  showIgnoreModal, problemToIgnore, openSevModal, openProblemDetail, openIgnoreDialog,
  handleProblemAck, unignoreProblem, terminateSshSession, handleIgnored,
  openEndpointHistoryFromModal, openHostFromModal
} = useDashboardIncidents(props, emit, t)

const assetViewMode = ref('table')
const tableDensity = ref('standard')
const selectedGroup = ref('')
const assetFilter = ref('')
const sortCol = ref('id')
const sortAsc = ref(true)

function setSort(col) {
  if (sortCol.value === col) sortAsc.value = !sortAsc.value
  else { sortCol.value = col; sortAsc.value = true }
}

function toggleKioskMode() {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {})
  else document.exitFullscreen?.().catch(() => {})
}

function handleKeyDown(e) {
  if (e.key !== 'Escape') return
  if (showIgnoreModal.value) showIgnoreModal.value = false
  else if (showProblemDetailModal.value) showProblemDetailModal.value = false
  else if (showSevModal.value) showSevModal.value = false
}

onMounted(() => window.addEventListener('keydown', handleKeyDown))
onUnmounted(() => window.removeEventListener('keydown', handleKeyDown))

const groupMeta = computed(() => extractGroupOptions(props.servers))
const upCount = computed(() => props.servers.filter(s => s.is_online).length)
const downCount = computed(() => props.servers.filter(s => !s.is_online && s.last_seen).length)
const activeProblems = computed(() => props.problems.filter(p => p.is_active && !p.is_ignored))
const dangerCount = computed(() => activeProblems.value.filter(p => p.severity === 'danger').length)
const criticalCount = computed(() => activeProblems.value.filter(p => p.severity === 'critical' || p.severity === 'average').length)
const warnCount = computed(() => activeProblems.value.filter(p => p.severity === 'warning').length)
const infoCount = computed(() => activeProblems.value.filter(p => !p.severity || p.severity === 'info').length)
const ignoredCount = computed(() => props.problems.filter(p => p.is_ignored).length)

const incidentDotClass = computed(() => {
  if (dangerCount.value > 0) return 'bg-rose-400 radar-critical'
  if (criticalCount.value > 0) return 'bg-orange-400 radar-critical'
  if (warnCount.value > 0) return 'bg-amber-400 radar-warning'
  if (infoCount.value > 0) return 'bg-cyan-400'
  return 'bg-emerald-400 beacon-live'
})

const incidentBadgeClass = computed(() => {
  if (activeProblems.value.length === 0) {
    return props.servers.length === 0 ? 'bg-gray-800/80 text-gray-400 border border-gray-700' : 'bg-emerald-950/80 text-emerald-300 border border-emerald-800'
  }
  if (dangerCount.value > 0) return 'bg-rose-950/80 text-rose-300 border border-rose-800 shadow-[0_0_6px_rgba(244,63,94,0.3)] radar-critical'
  if (criticalCount.value > 0) return 'bg-orange-950/80 text-orange-300 border border-orange-800 shadow-[0_0_6px_rgba(249,115,22,0.3)] radar-critical'
  if (warnCount.value > 0) return 'bg-amber-950/80 text-amber-300 border border-amber-800 shadow-[0_0_6px_rgba(245,158,11,0.3)] radar-warning'
  if (infoCount.value > 0) return 'bg-cyan-950/80 text-cyan-300 border border-cyan-800 shadow-[0_0_6px_rgba(56,189,248,0.3)]'
  return 'bg-slate-900/80 text-slate-400 border border-slate-700'
})

const filteredServers = computed(() => {
  let list = props.servers || []
  if (selectedGroup.value) list = list.filter(s => matchesGroupFilter(s.group_name, selectedGroup.value))
  if (assetFilter.value.trim()) {
    const q = assetFilter.value.toLowerCase().trim()
    list = list.filter(s => buildAssetSearchHaystack(s).includes(q))
  }
  const colKey = { hostname: 'hostname', uptime: 'uptime_secs', cpu: 'cpu', ram: 'mem_pct', storage: 'disk_pct', incidents: 'active_problems_count' }[sortCol.value]
  return [...list].sort((a, b) => {
    const aVal = sortCol.value === 'hostname' ? (a.hostname || '').toLowerCase() : (a[colKey || 'id'] || 0)
    const bVal = sortCol.value === 'hostname' ? (b.hostname || '').toLowerCase() : (b[colKey || 'id'] || 0)
    if (aVal < bVal) return sortAsc.value ? -1 : 1
    if (aVal > bVal) return sortAsc.value ? 1 : -1
    return 0
  })
})
</script>
