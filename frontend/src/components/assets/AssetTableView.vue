<template>
  <div class="space-y-4">
    <div class="hud-tactical-card p-3.5 px-4 rounded-xl flex items-center justify-between gap-3 shadow-lg">
      <span class="hud-corner-tr"></span>
      <span class="hud-corner-bl"></span>
      <div>
        <h2 class="text-sm font-bold text-gray-100 uppercase tracking-wider font-mono flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-cyan-400 beacon-live"></span>
          <span>ASSET INVENTORY MATRIX</span>
          <span v-if="assetCategory === 'servers'" class="text-xs text-cyan-400 font-bold">({{ filteredServers.length }} {{ t('nodes_monitored') }})</span>
          <span v-else class="text-xs text-cyan-400 font-bold">({{ endpointCount }} endpoints)</span>
        </h2>
        <p class="text-xs text-gray-400 font-mono mt-0.5">
          {{ assetCategory === 'servers' ? t('assets_subtitle') : 'Synthetic HTTP/HTTPS, ICMP network ping, and TCP port availability monitoring.' }}
        </p>
      </div>
      <div class="flex items-center gap-2 shrink-0 flex-wrap">
        <button v-if="assetCategory === 'servers'" type="button" @click="downloadAssetsCsv" class="px-2.5 py-1.5 rounded bg-[#060a14] border border-gray-700 hover:border-cyan-500/60 text-gray-200 hover:text-cyan-300 text-xs font-bold font-mono transition cursor-pointer flex items-center gap-1.5" title="Export Filtered Assets to CSV">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>Export CSV</span>
        </button>
        <button type="button" @click="showReportModal = true" class="px-2.5 py-1.5 rounded bg-[#060a14] border border-emerald-700/60 hover:border-emerald-400 text-emerald-300 text-xs font-bold font-mono transition cursor-pointer flex items-center gap-1.5" :title="assetCategory === 'endpoints' ? 'Open Endpoint SLA Report (CSV / PDF)' : 'Open Server SLA & Health Report (CSV / PDF)'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          <span>SLA Report</span>
        </button>
        <button v-if="assetCategory === 'servers' && !isViewer && (userPerms.can_manage_servers || userPerms.can_server_control)" @click="showAddModal = true" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold font-mono transition cursor-pointer shrink-0">+ Add Server</button>
        <button v-if="assetCategory === 'endpoints' && !isViewer && userPerms.can_probing !== false" @click="openAddEndpoint" class="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold font-mono transition cursor-pointer shrink-0">+ Add Endpoint</button>
      </div>
    </div>

    <div class="flex items-center gap-2 border-b border-gray-800/80 pb-2 font-mono text-xs">
      <button type="button" @click="assetCategory = 'servers'" class="px-3.5 py-1.5 rounded-lg border transition cursor-pointer flex items-center gap-2" :class="assetCategory === 'servers' ? 'bg-cyan-950/70 border-cyan-500/60 text-cyan-200 font-bold' : 'bg-[#070c18]/70 border-gray-800 text-gray-400 hover:text-gray-200 hover:border-gray-700'">
        <span>Servers</span>
        <span class="px-1.5 py-0.2 rounded text-[10px] bg-gray-900/90 text-cyan-300 border border-gray-700/70">{{ (servers || []).length }}</span>
      </button>
      <button type="button" @click="assetCategory = 'endpoints'" class="px-3.5 py-1.5 rounded-lg border transition cursor-pointer flex items-center gap-2" :class="assetCategory === 'endpoints' ? 'bg-cyan-950/70 border-cyan-500/60 text-cyan-200 font-bold' : 'bg-[#070c18]/70 border-gray-800 text-gray-400 hover:text-gray-200 hover:border-gray-700'">
        <span>Endpoints &amp; Network</span>
        <span class="px-1.5 py-0.2 rounded text-[10px] bg-gray-900/90 text-cyan-300 border border-gray-700/70">{{ endpointCount }}</span>
      </button>
    </div>

    <template v-if="assetCategory === 'servers'">
      <div class="hud-tactical-card rounded-xl p-4 space-y-3 shadow-2xl mb-8">
        <span class="hud-corner-tr"></span>
        <span class="hud-corner-bl"></span>

        <AssetFilterBar
          :servers="servers"
          v-model:group="groupFilter"
          v-model:status="statusFilter"
          v-model:environment="envFilter"
          v-model:search="searchQuery"
          :columns="columnsConfig"
          :filtered-count="filteredServers.length"
          :total-count="(servers || []).length"
          @reset="resetAssetFilters"
          @toggle-col="toggleColumn"
          @preset-col="applyColumnPreset"
          @reset-col="resetColumns"
        />

        <AssetServersTable
          :servers="paginatedServers"
          :total-filtered="filteredServers.length"
          :is-col-visible="isColVisible"
          :visible-columns-count="visibleColumnsCount"
          :is-viewer="isViewer"
          :permissions="userPerms"
          :probing-server-id="probingServerId"
          :has-dropdown-actions="hasDropdownActions"
          :active-dropdown-id="activeDropdownId"
          @sort="setSort"
          @open-workspace="(sid, tab) => $emit('open-workspace', sid, tab)"
          @probe-node="onProbeClick"
          @toggle-dropdown="toggleDropdown"
        />

        <NocTablePagination v-model:page="currentPage" v-model:pageSize="pageSize" :total="sortedServers.length" unitLabel="servers" :pageSizeOptions="[10, 25, 50, 100, 'all']" />
      </div>

      <EditHostModal :is-open="isEditHostOpen" :server="selectedServer" :current-user="currentUser" @close="isEditHostOpen = false" @updated="onHostUpdated" />
      <EditNoteModal :is-open="isEditNoteOpen" :server="selectedServer" @close="isEditNoteOpen = false" @updated="onHostUpdated" />
      <InjectKeyModal :is-open="isInjectKeyOpen" :server="selectedServer" @close="isInjectKeyOpen = false" @success="onKeyInjected" />
      <DeleteHostModal :is-open="isDeleteHostOpen" :server="selectedServer" @close="isDeleteHostOpen = false" @deleted="onHostDeleted" />

      <AssetActionDropdown
        :server="activeDropdownServer"
        :dropdown-style="dropdownStyle"
        :permissions="userPerms"
        @edit-host="openEditHost"
        @edit-note="openEditNote"
        @test-connection="testHostConnection"
        @inject-key="openInjectKey"
        @delete-host="openDeleteHost"
      />

      <Teleport to="body">
        <AddHostModal :is-open="showAddModal" :servers="servers" @close="showAddModal = false" @created="$emit('server-updated')" />
      </Teleport>
    </template>

    <EndpointInventoryTab v-else ref="endpointTabRef" :can-manage="!isViewer && userPerms.can_probing !== false" @edit-probe="openEditEndpoint" @count-updated="endpointCount = $event" />

    <Teleport to="body">
      <EndpointFormModal :is-open="showEndpointModal" :probe="editingProbe" :servers="servers" :is-scoped-operator="isScopedOperator" @close="showEndpointModal = false; editingProbe = null" @saved="onEndpointSaved" />
    </Teleport>
    <ReportPreviewModal :is-open="showReportModal" :scope="assetCategory" :group-name="groupFilter" @close="showReportModal = false" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { isViewerUser } from '../../utils/formatters'
import { useToast } from '../../utils/useToast'
import { exportCsv } from '../../utils/exportReports'
import { useAssetColumns, computeDropdownStyle } from '../../utils/useAssetColumns'
import { useAssetTableFilters } from '../../utils/useAssetTableFilters'
import EditHostModal from './modals/EditHostModal.vue'
import AddHostModal from './modals/AddHostModal.vue'
import EndpointFormModal from './modals/EndpointFormModal.vue'
import EndpointInventoryTab from './EndpointInventoryTab.vue'
import EditNoteModal from './modals/EditNoteModal.vue'
import InjectKeyModal from './modals/InjectKeyModal.vue'
import DeleteHostModal from './modals/DeleteHostModal.vue'
import AssetFilterBar from './AssetFilterBar.vue'
import AssetServersTable from './AssetServersTable.vue'
import AssetActionDropdown from './AssetActionDropdown.vue'
import NocTablePagination from '../common/NocTablePagination.vue'
import ReportPreviewModal from '../common/ReportPreviewModal.vue'

const props = defineProps({
  servers: { type: Array, default: () => [] },
  probingServerId: { type: Number, default: null },
  currentUser: { type: Object, default: null }
})

const emit = defineEmits(['open-workspace', 'probe-node', 'server-updated'])
const { t } = useI18n()
const toast = useToast()
const { columnsConfig, visibleColumnsCount, isColVisible, toggleColumn, applyColumnPreset, resetColumns } = useAssetColumns(t)

const assetCategory = ref(sessionStorage.getItem('pantau_assets_subtab') || 'servers')
watch(assetCategory, (val) => { try { sessionStorage.setItem('pantau_assets_subtab', val) } catch {} })

const isScopedOperator = computed(() => Boolean(props.currentUser && !props.currentUser.is_master_admin && props.currentUser.allowed_server_ids !== null && props.currentUser.allowed_server_ids !== undefined))
const endpointCount = ref(0)
const endpointTabRef = ref(null)
const showAddModal = ref(false)
const showEndpointModal = ref(false)
const editingProbe = ref(null)

function openAddEndpoint() { editingProbe.value = null; showEndpointModal.value = true }
function openEditEndpoint(prob) { editingProbe.value = prob; showEndpointModal.value = true }
function onEndpointSaved() { if (endpointTabRef.value?.fetchProbes) endpointTabRef.value.fetchProbes() }

const userPerms = computed(() => {
  if (!props.currentUser) return {}
  if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') {
    return { can_terminal: true, can_server_control: true, can_manage_servers: true, can_services: true, can_processes: true, can_firewall: true, can_users_sys: true, can_cron: true, can_apt: true, can_ssl: true, can_audit: true, can_file_manager: true }
  }
  return props.currentUser.permissions || {}
})
const isViewer = computed(() => isViewerUser(props.currentUser))
const hasDropdownActions = computed(() => !isViewer.value && Boolean(userPerms.value.can_server_control || userPerms.value.can_manage_servers))

const {
  groupFilter, envFilter, searchQuery, statusFilter,
  sortCol, sortAsc, pageSize, currentPage,
  resetAssetFilters, setSort, filteredServers, sortedServers, paginatedServers,
} = useAssetTableFilters(props)

const activeDropdownId = ref(null)
const activeDropdownServer = ref(null)
const dropdownStyle = ref({})
const isEditHostOpen = ref(false)
const isEditNoteOpen = ref(false)
const isInjectKeyOpen = ref(false)
const isDeleteHostOpen = ref(false)
const selectedServer = ref(null)
const showReportModal = ref(false)
function downloadAssetsCsv() {
  const headers = ['ID', 'Hostname', 'IP Address', 'Group', 'Environment', 'OS', 'Kernel', 'Agent Version', 'Status', 'CPU (%)', 'Upgradable Packages']
  const rows = (filteredServers.value || []).map((s) => [
    s.id, s.hostname, s.ip_address, s.group_name || 'Ungrouped', s.environment || 'production',
    s.os_label || 'Linux', s.kernel || '-', s.agent_version || '-', s.is_online ? 'ONLINE' : 'OFFLINE',
    s.metrics?.cpu != null ? Number(s.metrics.cpu).toFixed(1) : '', s.apt_upgradable ?? 0,
  ])
  exportCsv(`pantau-assets-${new Date().toISOString().slice(0, 10)}.csv`, headers, rows)
}

function closeDropdown() { activeDropdownId.value = null; activeDropdownServer.value = null }
function openEditHost(s) { closeDropdown(); selectedServer.value = s; isEditHostOpen.value = true }
function openEditNote(s) { closeDropdown(); selectedServer.value = s; isEditNoteOpen.value = true }
function openInjectKey(s) { closeDropdown(); selectedServer.value = s; isInjectKeyOpen.value = true }
function openDeleteHost(s) { closeDropdown(); selectedServer.value = s; isDeleteHostOpen.value = true }
function onHostUpdated(msg) { toast.success(msg || t('toast_host_updated')); emit('server-updated') }
function onKeyInjected(msg) { toast.success(msg || t('toast_key_success')) }
function onHostDeleted(msg) { toast.success(msg || t('toast_host_deleted')); emit('server-updated') }
function onProbeClick(sid) { closeDropdown(); emit('probe-node', sid) }

async function testHostConnection(s) {
  closeDropdown()
  toast.info(t('toast_testing_conn') || `Testing connection to ${s.hostname}...`)
  const token = localStorage.getItem('pantau_token')
  try {
    const res = await fetch(`/api/servers/${s.id}/test-connection`, { method: 'POST', headers: token ? { Authorization: `Bearer ${token}` } : {} })
    const data = await res.json()
    if (res.ok && data.ok) toast.success(data.message || data.output || t('toast_conn_success'))
    else toast.error(data.error || data.detail || t('toast_conn_failed'))
  } catch (err) {
    toast.error(t('toast_conn_failed') + ': ' + err.message)
  }
}

function toggleDropdown(s, event) {
  if (activeDropdownId.value === s.id) { closeDropdown(); return }
  activeDropdownId.value = s.id
  activeDropdownServer.value = s
  dropdownStyle.value = computeDropdownStyle(event?.currentTarget)
}

function handleKeydown(e) { if (e.key === 'Escape') closeDropdown() }

onMounted(async () => {
  for (const ev of ['click', 'resize', 'keydown']) window.addEventListener(ev, ev === 'keydown' ? handleKeydown : closeDropdown)
  window.addEventListener('scroll', closeDropdown, true)
  try {
    const res = await apiFetch('/api/probes')
    if (res.ok) { const data = await res.json(); endpointCount.value = data.summary?.total || 0 }
  } catch {}
})

onUnmounted(() => {
  for (const ev of ['click', 'resize', 'keydown']) window.removeEventListener(ev, ev === 'keydown' ? handleKeydown : closeDropdown)
  window.removeEventListener('scroll', closeDropdown, true)
})

</script>
