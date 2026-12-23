import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from './api'
import { confirmAction } from './useToast'

/**
 * Manages monitored services & systemd units filtering, sorting, pagination, and action APIs.
 */
export function useWorkspaceServices({ props, emit }) {
  const search = ref('')
  const statusFilter = ref('all')
  const bootFilter = ref('all')
  const sortKey = ref('name')
  const sortAsc = ref(true)
  const currentPage = ref(1)
  const pageSize = ref(10)

  const showAddForm = ref(false)
  const adding = ref(false)
  const addForm = ref({ service_name: '', port: '', process_name: '' })
  const historyTarget = ref(null)
  const activeHistoryService = computed(() => historyTarget.value || props.monitoredServices?.[0] || null)
  const logTarget = ref(null)
  const ignoreTarget = ref(null)
  const purgeTarget = ref(null)
  const cleaning = ref(false)
  const staleServices = computed(() => (props.monitoredServices || []).filter(ms => Boolean(ms.is_stale)))

  watch([() => props.serverId, () => props.monitoredServices], ([, list]) => {
    if (!list || list.length === 0) {
      historyTarget.value = null
      return
    }
    if (!historyTarget.value || !list.some(s => s.id === historyTarget.value.id)) {
      historyTarget.value = list[0]
    }
  }, { immediate: true })

  const menuTarget = ref(null)
  const menuKind = ref('systemd')
  const dropdownPos = ref({ top: 0, left: 0 })

  watch([search, statusFilter, bootFilter], () => { currentPage.value = 1 })

  const runningCount = computed(() => (props.services || []).filter(s => s.sub === 'running' || s.active === 'active' || s.status === 'up').length)
  const failedCount = computed(() => (props.services || []).filter(s => s.sub === 'failed' || s.active === 'failed' || s.status === 'failed').length)

  const filteredServices = computed(() => {
    return (props.services || []).filter(s => {
      const sub = (s.sub || '').toLowerCase()
      const act = (s.active || '').toLowerCase()
      const boot = (s.boot || '').toLowerCase()
      if (statusFilter.value === 'running' && sub !== 'running' && act !== 'active') return false
      if (statusFilter.value === 'exited' && sub !== 'exited') return false
      if (statusFilter.value === 'failed' && sub !== 'failed' && act !== 'failed') return false
      if (statusFilter.value === 'inactive' && (sub === 'running' || act === 'active')) return false
      if (bootFilter.value === 'enabled' && boot !== 'enabled') return false
      if (bootFilter.value === 'disabled' && boot !== 'disabled') return false
      if (bootFilter.value === 'static' && boot !== 'static' && boot !== 'masked') return false
      if (search.value.trim()) {
        const q = search.value.toLowerCase()
        if (!`${s.name || ''} ${s.description || ''}`.toLowerCase().includes(q)) return false
      }
      return true
    }).sort((a, b) => {
      const va = String(a[sortKey.value] || '').toLowerCase()
      const vb = String(b[sortKey.value] || '').toLowerCase()
      return sortAsc.value ? va.localeCompare(vb) : vb.localeCompare(va)
    })
  })

  const paginatedServices = computed(() => {
    if (pageSize.value === 'all') return filteredServices.value
    const limit = parseInt(pageSize.value, 10) || 10
    return filteredServices.value.slice((currentPage.value - 1) * limit, currentPage.value * limit)
  })

  function toggleSort(key) {
    if (sortKey.value === key) sortAsc.value = !sortAsc.value
    else { sortKey.value = key; sortAsc.value = true }
  }

  const isUnitActive = (s) => s.sub === 'running' || s.active === 'active' || s.status === 'up'

  function isProtected(name) {
    const n = String(name || '').toLowerCase()
    return [
      'agent_pantau', 'agent-pantau', 'pantau-agent', 'pantau-server',
      'sshd', 'ssh', 'systemd', 'dbus', 'networkmanager', 'networking',
      'udev', 'journald', 'polkit', 'getty', 'logind',
      'cloudflared', 'ufw', 'firewalld',
    ].some(p => n.includes(p))
  }

  function hasSystemdUnit(ms) {
    if (!ms) return false
    const units = props.services || []
    if (units.length === 0) return true
    const candidates = [ms.process_name, ms.service_name]
      .filter(Boolean)
      .map(v => String(v).replace(/\.service$/i, '').trim().toLowerCase())
    return units.some(u => {
      const uname = String(u.name || u.unit || '').replace(/\.service$/i, '').trim().toLowerCase()
      return candidates.includes(uname)
    })
  }

  function svcBadgeClass(s) {
    if (s.sub === 'failed' || s.active === 'failed') return 'bg-rose-950 text-rose-300 border border-rose-800'
    if (isUnitActive(s)) return 'bg-emerald-950 text-emerald-300 border border-emerald-800'
    return 'bg-gray-800 text-gray-400 border border-gray-700'
  }

  const dropdownStyle = computed(() => ({
    position: 'fixed',
    top: `${dropdownPos.value.top}px`,
    left: `${dropdownPos.value.left}px`,
    width: '175px',
  }))

  function openMenu(kind, item, event) {
    if (menuTarget.value === item && menuKind.value === kind) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 210),
      left: Math.max(8, Math.min(rect.right - 175, window.innerWidth - 183)),
    }
    menuKind.value = kind
    menuTarget.value = item
  }

  function execSvc(action, unit) {
    menuTarget.value = null
    emit('service-action', { action, unit })
  }

  function openLogs(targetObj) {
    menuTarget.value = null
    logTarget.value = targetObj
  }

  async function submitAddService() {
    adding.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/services/add`, {
        method: 'POST',
        body: JSON.stringify(addForm.value),
      })
      const data = await res.json()
      if (res.ok && data.ok) {
        addForm.value = { service_name: '', port: '', process_name: '' }
        showAddForm.value = false
        emit('monitored-updated', { ok: true, message: data.message })
      } else {
        emit('monitored-updated', { ok: false, message: data.detail || 'Failed to add service' })
      }
    } finally {
      adding.value = false
    }
  }

  function openIgnoreModal(ms) {
    menuTarget.value = null
    ignoreTarget.value = ms
  }

  function openPurgeModal(ms) {
    menuTarget.value = null
    purgeTarget.value = ms
  }

  async function unignoreService(ms) {
    menuTarget.value = null
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/services/${ms.id}/unignore`, {
        method: 'POST',
      })
      const data = await res.json().catch(() => ({}))
      emit('monitored-updated', { ok: res.ok && data.ok, message: data.message || data.detail })
    } catch (err) {
      emit('monitored-updated', { ok: false, message: err.message || 'Network error' })
    }
  }

  async function deleteMonitoredService(ms) {
    menuTarget.value = null
    if (!ms?.id) return
    const ok = await confirmAction({
      title: 'Delete Monitored Service',
      message: `Remove '${ms.service_name}' from Pantau Server monitoring? Client server will not be modified.`,
      confirmText: 'Delete',
      variant: 'danger',
    })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/services/${ms.id}`, {
        method: 'DELETE',
      })
      const data = await res.json().catch(() => ({}))
      emit('monitored-updated', { ok: res.ok && data.ok, message: data.message || data.detail || 'Failed to delete monitored service' })
    } catch (err) {
      emit('monitored-updated', { ok: false, message: err.message || 'Network error' })
    }
  }

  async function cleanStale() {
    const list = staleServices.value
    if (!list.length || cleaning.value) return
    const previewNames = list.map(s => s.service_name).join(', ')
    const ok = await confirmAction({
      title: 'Clean Stale Services',
      message: `Remove ${list.length} stale service record(s) from Pantau Server monitoring? Client server will not be modified.\n\n${previewNames}`,
      confirmText: 'Clean',
      variant: 'warning',
    })
    if (!ok) return
    cleaning.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/services/clean-stale`, {
        method: 'POST',
      })
      const data = await res.json().catch(() => ({}))
      emit('monitored-updated', { ok: res.ok && data.ok, message: data.message || data.detail })
    } catch (err) {
      emit('monitored-updated', { ok: false, message: err.message || 'Network error' })
    } finally {
      cleaning.value = false
    }
  }

  const closeMenu = () => { menuTarget.value = null }
  onMounted(() => document.addEventListener('click', closeMenu))
  onUnmounted(() => document.removeEventListener('click', closeMenu))

  return {
    search, statusFilter, bootFilter, currentPage, pageSize,
    showAddForm, adding, addForm, historyTarget, activeHistoryService, logTarget,
    ignoreTarget, purgeTarget, cleaning, staleServices,
    menuTarget, menuKind, runningCount, failedCount,
    filteredServices, paginatedServices, dropdownStyle,
    toggleSort, isUnitActive, isProtected, hasSystemdUnit, svcBadgeClass,
    openMenu, execSvc, openLogs, submitAddService,
    openIgnoreModal, openPurgeModal, unignoreService, deleteMonitoredService, cleanStale,
  }
}
