<template>
  <div class="space-y-4">
    <div class="noc-panel p-3.5 px-4 rounded-lg flex items-center justify-between gap-3">
      <div>
        <h2 class="text-sm font-bold text-noc-text uppercase tracking-wider flex items-center gap-2">
          <span>Asset Inventory</span>
          <span v-if="assetCategory === 'servers'" class="text-xs text-noc-accent font-bold">({{ filteredServers.length }} {{ t('nodes_monitored') }})</span>
          <span v-else-if="assetCategory === 'endpoints'" class="text-xs text-noc-accent font-bold">({{ endpointCount }} endpoints)</span>
          <span v-else class="text-xs text-noc-accent font-bold">({{ networkDeviceCount }} devices)</span>
        </h2>
        <p class="text-xs text-noc-muted mt-0.5">
          {{ assetCategory === 'servers' ? t('assets_subtitle') : (assetCategory === 'endpoints' ? 'HTTP/HTTPS, ICMP ping, and TCP port checks.' : 'Universal SNMP router, switch, and ISP bandwidth monitoring.') }}
        </p>
      </div>
      <div class="flex items-center gap-2 shrink-0 flex-wrap">
        <button v-if="assetCategory !== 'network'" type="button" @click="showReportModal = true" class="px-2.5 py-1.5 rounded-md bg-noc-void border border-noc-border hover:border-noc-border-strong text-noc-sub hover:text-noc-text text-xs font-semibold transition cursor-pointer flex items-center gap-1.5" :title="assetCategory === 'endpoints' ? 'Download Endpoint Report (CSV / SLA PDF)' : 'Download Server Report (CSV / SLA PDF)'">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>Download</span>
        </button>
        <button v-if="assetCategory === 'servers' && !isViewer && (userPerms.can_manage_servers || userPerms.can_server_control)" @click="showAddModal = true" class="px-3 py-1.5 rounded-md border noc-accent-active hover:brightness-110 text-xs font-semibold transition cursor-pointer shrink-0">+ Add Server</button>
        <button v-if="assetCategory === 'endpoints' && !isViewer && Boolean(userPerms.can_probing)" @click="openAddEndpoint" class="px-3 py-1.5 rounded-md border noc-accent-active hover:brightness-110 text-xs font-semibold transition cursor-pointer shrink-0">+ Add Endpoint</button>
        <button v-if="assetCategory === 'network' && !isViewer && Boolean(userPerms.can_probing || userPerms.can_manage_servers)" @click="openAddNetworkDevice" class="px-3 py-1.5 rounded-md border noc-accent-active hover:brightness-110 text-xs font-semibold transition cursor-pointer shrink-0">+ Add Device</button>
      </div>
    </div>

    <div class="flex items-center gap-2 border-b border-noc-border pb-2 text-xs">
      <button type="button" @click="assetCategory = 'servers'" class="px-3.5 py-1.5 rounded-md border transition cursor-pointer flex items-center gap-2" :class="assetCategory === 'servers' ? 'noc-accent-active font-semibold' : 'bg-noc-surface border-noc-border text-noc-muted hover:text-noc-text hover:border-noc-border-strong'">
        <span>Servers</span>
        <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-noc-elevated text-noc-sub border border-noc-border">{{ (servers || []).length }}</span>
      </button>
      <button type="button" @click="assetCategory = 'endpoints'" class="px-3.5 py-1.5 rounded-md border transition cursor-pointer flex items-center gap-2" :class="assetCategory === 'endpoints' ? 'noc-accent-active font-semibold' : 'bg-noc-surface border-noc-border text-noc-muted hover:text-noc-text hover:border-noc-border-strong'">
        <span>Endpoints</span>
        <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-noc-elevated text-noc-sub border border-noc-border">{{ endpointCount }}</span>
      </button>
      <button type="button" @click="assetCategory = 'network'" class="px-3.5 py-1.5 rounded-md border transition cursor-pointer flex items-center gap-2" :class="assetCategory === 'network' ? 'noc-accent-active font-semibold' : 'bg-noc-surface border-noc-border text-noc-muted hover:text-noc-text hover:border-noc-border-strong'">
        <span>Network Devices</span>
        <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-noc-elevated text-noc-sub border border-noc-border">{{ networkDeviceCount }}</span>
      </button>
    </div>

    <template v-if="assetCategory === 'servers'">
      <div class="noc-panel rounded-lg p-4 space-y-3 mb-8">
        <div class="flex items-center justify-between flex-wrap gap-2 border-b border-noc-border pb-2.5">
          <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text flex items-center gap-2">
            <svg class="w-3.5 h-3.5 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
              <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
            </svg>
            <span>Server Assets</span>
          </h3>
          <div class="flex items-center gap-3">
            <span class="text-[11px] font-mono text-noc-muted">{{ filteredServers.length }} of {{ (servers || []).length }} servers</span>
            <div class="inline-flex bg-noc-void border border-noc-border rounded-md p-0.5 text-xs">
              <button
                type="button"
                @click="serverViewMode = 'table'"
                class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5 border"
                :class="serverViewMode === 'table' ? 'noc-accent-active font-semibold' : 'border-transparent text-noc-muted hover:text-noc-text'"
              >
                <span>{{ t('dash_view_table') }}</span>
              </button>
              <button
                type="button"
                @click="serverViewMode = 'grid'"
                class="px-2 py-1 rounded transition cursor-pointer flex items-center gap-1.5 border"
                :class="serverViewMode === 'grid' ? 'noc-accent-active font-semibold' : 'border-transparent text-noc-muted hover:text-noc-text'"
              >
                <span>{{ t('dash_view_grid') }}</span>
              </button>
            </div>
          </div>
        </div>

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
          v-if="serverViewMode === 'table'"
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

        <DashboardAssetGrid
          v-else
          :servers="paginatedServers"
          @inspect-node="(sid) => $emit('open-workspace', sid, 'overview')"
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
        @open-workspace="(s) => { closeDropdown(); $emit('open-workspace', s.id, 'overview') }"
        @probe-node="(s) => onProbeClick(s.id)"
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

    <EndpointInventoryTab v-else-if="assetCategory === 'endpoints'" ref="endpointTabRef" :can-manage="!isViewer && Boolean(userPerms.can_probing)" @edit-probe="openEditEndpoint" @count-updated="endpointCount = $event" />

    <NetworkDevicesTab v-else ref="networkTabRef" :can-manage="!isViewer && Boolean(userPerms.can_probing || userPerms.can_manage_servers)" @inspect="openInspectNetworkDevice" @edit="openEditNetworkDevice" @count-updated="networkDeviceCount = $event" />

    <Teleport to="body">
      <EndpointFormModal :is-open="showEndpointModal" :probe="editingProbe" :servers="servers" :is-scoped-operator="isScopedOperator" @close="showEndpointModal = false; editingProbe = null" @saved="onEndpointSaved" />
      <NetworkDeviceFormModal :is-open="showNetworkFormModal" :device="editingNetworkDevice" @close="showNetworkFormModal = false; editingNetworkDevice = null" @saved="onNetworkSaved" />
      <NetworkDeviceDetailModal :is-open="showNetworkDetailModal" :device-id="inspectingNetworkDeviceId" :can-manage="!isViewer && Boolean(userPerms.can_probing || userPerms.can_manage_servers)" @close="showNetworkDetailModal = false" @updated="onNetworkSaved" />
    </Teleport>
    <ReportPreviewModal v-if="assetCategory !== 'network'" :is-open="showReportModal" :scope="assetCategory" :group-name="groupFilter" @close="showReportModal = false" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { isViewerUser } from '../../utils/formatters'
import { useToast } from '../../utils/useToast'
import { useAssetColumns, computeDropdownStyle } from '../../utils/useAssetColumns'
import { useAssetTableFilters } from '../../utils/useAssetTableFilters'
import { useControlPlaneStore } from '../../stores/controlPlane'
import EditHostModal from './modals/EditHostModal.vue'
import AddHostModal from './modals/AddHostModal.vue'
import EndpointFormModal from './modals/EndpointFormModal.vue'
import EndpointInventoryTab from './EndpointInventoryTab.vue'
import NetworkDevicesTab from './NetworkDevicesTab.vue'
import NetworkDeviceFormModal from './modals/NetworkDeviceFormModal.vue'
import NetworkDeviceDetailModal from './modals/NetworkDeviceDetailModal.vue'
import EditNoteModal from './modals/EditNoteModal.vue'
import InjectKeyModal from './modals/InjectKeyModal.vue'
import DeleteHostModal from './modals/DeleteHostModal.vue'
import AssetFilterBar from './AssetFilterBar.vue'
import AssetServersTable from './AssetServersTable.vue'
import AssetActionDropdown from './AssetActionDropdown.vue'
import DashboardAssetGrid from '../dashboard/DashboardAssetGrid.vue'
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
const store = useControlPlaneStore()
const { columnsConfig, visibleColumnsCount, isColVisible, toggleColumn, applyColumnPreset, resetColumns } = useAssetColumns(t)

const assetCategory = ref(store.requestedAssetCategory || sessionStorage.getItem('pantau_assets_subtab') || 'servers')
if (store.requestedAssetCategory) store.requestedAssetCategory = null
watch(() => store.requestedAssetCategory, (val) => {
  if (val) {
    assetCategory.value = val
    store.requestedAssetCategory = null
  }
})
watch(assetCategory, (val) => { try { sessionStorage.setItem('pantau_assets_subtab', val) } catch {} })

const serverViewMode = ref(localStorage.getItem('pantau_asset_view_mode_v1') || 'table')
watch(serverViewMode, (val) => { try { localStorage.setItem('pantau_asset_view_mode_v1', val) } catch {} })

const isScopedOperator = computed(() => Boolean(props.currentUser && !props.currentUser.is_master_admin && props.currentUser.allowed_server_ids !== null && props.currentUser.allowed_server_ids !== undefined))
const endpointCount = ref(0)
const networkDeviceCount = ref(0)
const endpointTabRef = ref(null)
const networkTabRef = ref(null)
const showAddModal = ref(false)
const showEndpointModal = ref(false)
const showNetworkFormModal = ref(false)
const showNetworkDetailModal = ref(false)
const editingProbe = ref(null)
const editingNetworkDevice = ref(null)
const inspectingNetworkDeviceId = ref(null)

function openAddEndpoint() { editingProbe.value = null; showEndpointModal.value = true }
function openEditEndpoint(prob) { editingProbe.value = prob; showEndpointModal.value = true }
function onEndpointSaved() { if (endpointTabRef.value?.fetchProbes) endpointTabRef.value.fetchProbes() }
function openAddNetworkDevice() { editingNetworkDevice.value = null; showNetworkFormModal.value = true }
function openEditNetworkDevice(dev) { editingNetworkDevice.value = dev; showNetworkFormModal.value = true }
function openInspectNetworkDevice(dev) { inspectingNetworkDeviceId.value = dev.id; showNetworkDetailModal.value = true }
function onNetworkSaved() { if (networkTabRef.value?.fetchDevices) networkTabRef.value.fetchDevices() }

const userPerms = computed(() => {
  if (!props.currentUser) return {}
  if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') {
    return { can_terminal: true, can_server_control: true, can_manage_servers: true, can_probing: true, can_services: true, can_processes: true, can_firewall: true, can_users_sys: true, can_cron: true, can_apt: true, can_ssl: true, can_audit: true, can_file_manager: true }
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
  try {
    const res = await apiFetch(`/api/servers/${s.id}/test-connection`, { method: 'POST' })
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
  try {
    const res = await apiFetch('/api/network-devices')
    if (res.ok) { const data = await res.json(); networkDeviceCount.value = data.summary?.total || 0 }
  } catch {}
})

onUnmounted(() => {
  for (const ev of ['click', 'resize', 'keydown']) window.removeEventListener(ev, ev === 'keydown' ? handleKeydown : closeDropdown)
  window.removeEventListener('scroll', closeDropdown, true)
})

</script>
