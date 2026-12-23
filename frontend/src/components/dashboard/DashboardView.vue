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
      :endpoint-summary="endpointSummary"
      :network-summary="networkSummary"
      @nav="$emit('nav', $event)"
      @open-sev="openSevModal"
    />

    <DashboardResourceOverview
      :servers="servers"
      :endpoint-summary="endpointSummary"
      :network-summary="networkSummary"
      @inspect-node="$emit('inspect-node', $event)"
      @nav="$emit('nav', $event)"
    />

    <DashboardIncidentsPanel
      :active-problems="activeProblems"
      :server-count="servers.length"
      :incident-dot-class="incidentDotClass"
      :incident-badge-class="incidentBadgeClass"
      @nav="$emit('nav', $event)"
      @open-detail="openProblemDetail"
    />

    <div id="dash-assets-card" class="noc-panel rounded-lg overflow-hidden mb-8">

      <DashboardAssetsToolbar
        v-model:asset-view-mode="assetViewMode"
        v-model:table-density="tableDensity"
        v-model:selected-group="selectedGroup"
        v-model:asset-filter="assetFilter"
        :group-meta="groupMeta"
        @reset-filters="selectedGroup = ''; assetFilter = ''"
      />

      <DashboardAssetsTable
        v-if="assetViewMode === 'table'"
        :servers="filteredServers"
        :table-density="tableDensity"
        :sort-col="sortCol"
        :sort-asc="sortAsc"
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
import DashboardResourceOverview from './DashboardResourceOverview.vue'
import DashboardIncidentsPanel from './DashboardIncidentsPanel.vue'
import DashboardAssetsToolbar from './DashboardAssetsToolbar.vue'
import DashboardAssetGrid from './DashboardAssetGrid.vue'
import DashboardAssetsTable from './DashboardAssetsTable.vue'
import IgnoreProblemModal from './IgnoreProblemModal.vue'
import EndpointHistoryModal from '../assets/modals/EndpointHistoryModal.vue'
import { apiFetch } from '../../utils/api'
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
  showSevModal, activeSev, historyProbe,
  showIgnoreModal, problemToIgnore, openSevModal, openProblemDetail, openIgnoreDialog,
  handleProblemAck, unignoreProblem, handleIgnored,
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

function handleKeyDown(e) {
  if (e.key !== 'Escape') return
  if (showIgnoreModal.value) showIgnoreModal.value = false
  else if (showSevModal.value) showSevModal.value = false
}

const endpointSummary = ref({ total: 0, up: 0, down: 0, degraded: 0, avg_latency_ms: null, avg_uptime_24h: null })
const networkSummary = ref({ total: 0, up: 0, degraded: 0, down: 0 })

async function fetchInfraSummaries() {
  try {
    const [epRes, netRes] = await Promise.all([
      apiFetch('/api/probes'),
      apiFetch('/api/network-devices'),
    ])
    if (epRes.ok) {
      const epData = await epRes.json()
      if (epData.summary) endpointSummary.value = epData.summary
    }
    if (netRes.ok) {
      const netData = await netRes.json()
      if (netData.summary) networkSummary.value = netData.summary
    }
  } catch {
    // Non-blocking passive summary fetch
  }
}

let infraPollTimer = null
onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
  fetchInfraSummaries()
  infraPollTimer = setInterval(fetchInfraSummaries, 20000)
})
onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
  if (infraPollTimer) clearInterval(infraPollTimer)
})

const groupMeta = computed(() => extractGroupOptions(props.servers))
const upCount = computed(() => props.servers.filter(s => s.is_online).length)
const downCount = computed(() => props.servers.filter(s => !s.is_online).length)
const activeProblems = computed(() => props.problems.filter(p => p.is_active && !p.is_ignored))
const dangerCount = computed(() => activeProblems.value.filter(p => p.severity === 'danger').length)
const criticalCount = computed(() => activeProblems.value.filter(p => p.severity === 'critical' || p.severity === 'average').length)
const warnCount = computed(() => activeProblems.value.filter(p => p.severity === 'warning').length)
const infoCount = computed(() => activeProblems.value.filter(p => !p.severity || p.severity === 'info').length)
const ignoredCount = computed(() => props.problems.filter(p => p.is_ignored).length)

const incidentDotClass = computed(() => {
  if (dangerCount.value > 0) return 'bg-rose-400'
  if (criticalCount.value > 0) return 'bg-orange-400'
  if (warnCount.value > 0) return 'bg-amber-400'
  if (infoCount.value > 0) return 'bg-cyan-400'
  return 'bg-emerald-400'
})

const incidentBadgeClass = computed(() => {
  if (activeProblems.value.length === 0) {
    return props.servers.length === 0 ? 'bg-gray-800/80 text-gray-400 border border-gray-700' : 'bg-emerald-950/80 text-emerald-300 border border-emerald-800'
  }
  if (dangerCount.value > 0) return 'bg-rose-950/80 text-rose-300 border border-rose-800'
  if (criticalCount.value > 0) return 'bg-orange-950/80 text-orange-300 border border-orange-800'
  if (warnCount.value > 0) return 'bg-amber-950/80 text-amber-300 border border-amber-800'
  if (infoCount.value > 0) return 'bg-cyan-950/80 text-cyan-300 border border-cyan-800'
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
