import { ref, computed, watch } from 'vue'
import { apiFetch } from './api'
import { isViewerUser } from './formatters'
import { useFloatingDropdown } from './useFloatingDropdown'
import { useToast, confirmAction } from './useToast'

/**
 * Manages workspace incident filtering, pagination, permissions, and context-aware mitigations.
 */
export function useWorkspaceProblems({ props, emit }) {
  const toast = useToast()

  const sevFilter = ref('')
  const searchQuery = ref('')
  const currentPage = ref(1)
  const pageSize = ref(10)
  const detailModalOpen = ref(false)
  const ignoreModalOpen = ref(false)
  const selectedProb = ref(null)
  const actionRefreshKey = ref(0)

  const isViewer = computed(() => isViewerUser(props.currentUser))

  function hasPerm(permKey) {
    if (!props.currentUser) return false
    if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') return true
    return Boolean(props.currentUser.permissions?.[permKey])
  }

  const displayList = computed(() => props.problems || [])
  const activeCount = computed(() => displayList.value.filter(p => !p.resolved_at && !p.is_ignored).length)
  const ignoredCount = computed(() => displayList.value.filter(p => !p.resolved_at && Boolean(p.is_ignored)).length)
  const closedCount = computed(() => displayList.value.filter(p => Boolean(p.resolved_at)).length)

  const filteredProblems = computed(() => {
    return displayList.value.filter((p) => {
      if (sevFilter.value === 'ignored') {
        if (p.resolved_at || !p.is_ignored) return false
      } else if (sevFilter.value) {
        if (p.resolved_at || p.is_ignored) return false
        const s = (p.severity || 'info').toLowerCase()
        if (sevFilter.value === 'critical') {
          if (s !== 'critical' && s !== 'average') return false
        } else if (s !== sevFilter.value) {
          return false
        }
      }
      if (searchQuery.value.trim()) {
        const q = searchQuery.value.toLowerCase()
        const hay = `${p.message || ''} ${p.key || ''} ${p.tip || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  })

  const pagedProblems = computed(() => {
    if (pageSize.value === 'all') return filteredProblems.value
    const start = (currentPage.value - 1) * pageSize.value
    return filteredProblems.value.slice(start, start + pageSize.value)
  })

  watch([sevFilter, searchQuery], () => { currentPage.value = 1 })

  const dropdown = useFloatingDropdown()

  function openDetail(prob) {
    selectedProb.value = prob
    detailModalOpen.value = true
  }

  function openIgnore(prob) {
    selectedProb.value = prob
    ignoreModalOpen.value = true
  }

  function onIgnored() {
    ignoreModalOpen.value = false
    actionRefreshKey.value++
    emit('refresh')
  }

  function getAttackerIps(prob) {
    const src = prob?.context?.source_ips
    if (!src) return []
    if (Array.isArray(src)) {
      return src.map(x => (typeof x === 'string' ? x : x?.ip)).filter(Boolean).slice(0, 10)
    }
    if (typeof src === 'object') {
      return Object.keys(src).filter(Boolean).slice(0, 10)
    }
    return []
  }

  async function dispatchAction(action, params, successMsg, { skipRefresh = false } = {}) {
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/actions`, {
        method: 'POST',
        body: JSON.stringify({ action, params }),
      })
      const data = await res.json()
      if (!res.ok || !data.ok) {
        toast.error(data.detail || `Action '${action}' failed`)
        return false
      }
      if (successMsg) toast.success(successMsg || data.message || 'Command queued')
      else if (successMsg === undefined) toast.success(data.message || 'Command queued')
      if (!skipRefresh) {
        actionRefreshKey.value++
        emit('refresh')
      }
      return true
    } catch (e) {
      toast.error(`Network error while executing '${action}'`)
      return false
    }
  }

  async function mitigateRestartService(prob) {
    const svcName = prob.log_unit || prob.key.split(':')[1] || ''
    if (!svcName) return
    const ok = await confirmAction({ title: 'Restart Service', message: `Restart service '${svcName}' on this host?`, variant: 'warning' })
    if (ok) await dispatchAction('restart_service', { name: svcName }, `Restart queued for ${svcName}`)
  }

  async function mitigateBlockIps(prob) {
    const ips = getAttackerIps(prob)
    if (!ips.length) return
    const ok = await confirmAction({ title: 'Block Attacker IPs', message: `Block ${ips.length} attacker IP(s) via host firewall: ${ips.join(', ')}?`, variant: 'danger' })
    if (!ok) return
    let blocked = 0
    for (const ip of ips) {
      if (await dispatchAction('block_ip', { ip }, null, { skipRefresh: true })) blocked++
    }
    if (blocked > 0) {
      toast.success(`Queued firewall block for ${blocked} IP(s)`)
      actionRefreshKey.value++
      emit('refresh')
    }
  }

  async function mitigateUpdateAgent() {
    const ok = await confirmAction({ title: 'Update Agent (OTA)', message: 'Dispatch OTA agent update to this host?', variant: 'warning' })
    if (ok) await dispatchAction('update_agent', {}, 'Agent OTA update queued')
  }

  async function postProblemToggle(pid, endpoint, successMsg, failMsg) {
    try {
      const res = await apiFetch(`/api/problems/${pid}/${endpoint}`, { method: 'POST' })
      const data = await res.json()
      if (data.ok) {
        toast.success(successMsg)
        emit('refresh')
      } else {
        toast.error(data.detail || failMsg)
      }
    } catch (e) {
      toast.error('Network error')
    }
  }

  const unackProblem = (pid) => postProblemToggle(pid, 'unack', 'Acknowledgement cleared', 'Failed to clear acknowledgement')
  const unignoreProblem = (pid) => postProblemToggle(pid, 'unignore', 'Incident monitoring resumed', 'Failed to resume monitoring')

  return {
    sevFilter, searchQuery, currentPage, pageSize,
    detailModalOpen, ignoreModalOpen, selectedProb, actionRefreshKey,
    isViewer, hasPerm, displayList, activeCount, ignoredCount, closedCount,
    filteredProblems, pagedProblems,
    ...dropdown,
    openDetail, openIgnore, onIgnored, getAttackerIps,
    mitigateRestartService, mitigateBlockIps, mitigateUpdateAgent,
    unackProblem, unignoreProblem,
  }
}
