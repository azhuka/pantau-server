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
      <div class="flex items-center gap-2 shrink-0">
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
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from '../../i18n'
import { apiFetch } from '../../utils/api'
import { isViewerUser } from '../../utils/formatters'
import { useToast } from '../../utils/useToast'
import { useAssetColumns, computeDropdownStyle } from '../../utils/useAssetColumns'
import { matchesGroupFilter, matchesAssetStatus, buildAssetSearchHaystack } from '../../utils/filterHelpers'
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

const groupFilter = ref('')
const envFilter = ref('')
const searchQuery = ref('')
const statusFilter = ref('all')
function resetAssetFilters() { groupFilter.value = ''; envFilter.value = ''; statusFilter.value = 'all'; searchQuery.value = '' }

const activeDropdownId = ref(null)
const activeDropdownServer = ref(null)
const dropdownStyle = ref({})
const isEditHostOpen = ref(false)
const isEditNoteOpen = ref(false)
const isInjectKeyOpen = ref(false)
const isDeleteHostOpen = ref(false)
const selectedServer = ref(null)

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

const sortCol = ref('id')
const sortAsc = ref(true)
function setSort(col) { if (sortCol.value === col) sortAsc.value = !sortAsc.value; else { sortCol.value = col; sortAsc.value = true } }

const filteredServers = computed(() => {
  let list = props.servers || []
  if (groupFilter.value) list = list.filter(s => matchesGroupFilter(s.group_name, groupFilter.value))
  if (statusFilter.value && statusFilter.value !== 'all') list = list.filter(s => matchesAssetStatus(s, statusFilter.value))
  if (envFilter.value) list = list.filter(s => String(s.tier || 2) === envFilter.value)
  if (!searchQuery.value.trim()) return list
  const q = searchQuery.value.toLowerCase().trim()
  return list.filter(s => buildAssetSearchHaystack(s).includes(q))
})

const sortedServers = computed(() => {
  const list = [...filteredServers.value]
  if (!sortCol.value || sortCol.value === 'id') return list
  return list.sort((a, b) => {
    let aVal = sortCol.value === 'uptime' ? (a.uptime_secs || 0) : (sortCol.value === 'last_seen' ? (a.last_seen ? new Date(a.last_seen).getTime() : 0) : a[sortCol.value])
    let bVal = sortCol.value === 'uptime' ? (b.uptime_secs || 0) : (sortCol.value === 'last_seen' ? (b.last_seen ? new Date(b.last_seen).getTime() : 0) : b[sortCol.value])
    if (sortCol.value === 'hostname' || typeof aVal === 'string') { aVal = (aVal || '').toLowerCase(); bVal = (bVal || '').toLowerCase() }
    if (aVal < bVal) return sortAsc.value ? -1 : 1
    if (aVal > bVal) return sortAsc.value ? 1 : -1
    return 0
  })
})

const pageSize = ref(10)
const currentPage = ref(1)
const paginatedServers = computed(() => {
  if (pageSize.value === 'all') return sortedServers.value
  const limit = parseInt(pageSize.value, 10) || 10
  return sortedServers.value.slice((currentPage.value - 1) * limit, currentPage.value * limit)
})
watch([groupFilter, envFilter, searchQuery, statusFilter], () => { currentPage.value = 1 })
</script>
