import { ref } from 'vue'
import { apiFetch } from './api'
import { useToast } from './useToast'
import { useControlPlaneStore } from '../stores/controlPlane'

export function useDashboardIncidents(props, emit, t) {
  const toast = useToast()
  const store = useControlPlaneStore()

  const showSevModal = ref(false)
  const activeSev = ref('danger')
  const historyProbe = ref(null)
  const showIgnoreModal = ref(false)
  const problemToIgnore = ref(null)

  function openSevModal(sev) {
    activeSev.value = sev
    showSevModal.value = true
  }

  function openProblemDetail(p) {
    store.openIncidentDetail(p, { onRefresh: () => emit('refresh-problems') })
  }

  function openIgnoreDialog(p) {
    problemToIgnore.value = p
    showIgnoreModal.value = true
  }

  async function handleProblemAck(pid) {
    try {
      const res = await apiFetch(`/api/problems/${pid}/ack`, {
        method: 'POST',
      })
      const data = await res.json()
      if (data.ok) {
        emit('refresh-problems')
      } else {
        toast.error(data.detail || 'Failed to acknowledge incident')
      }
    } catch (err) {
      console.error('Failed to acknowledge problem:', err)
    }
  }

  async function unignoreProblem(pid) {
    try {
      const res = await apiFetch(`/api/problems/${pid}/unignore`, {
        method: 'POST',
      })
      const data = await res.json()
      if (data.ok) emit('refresh-problems')
      else toast.error(data.detail || 'Failed to unignore incident')
    } catch (err) {
      console.error('Failed to unignore problem:', err)
    }
  }

  function handleIgnored() {
    emit('refresh-problems')
  }

  function openEndpointHistoryFromModal(p) {
    showSevModal.value = false
    if (p?.probe_id) {
      historyProbe.value = { id: p.probe_id, name: p.probe_name || p.hostname || 'Endpoint' }
    }
  }

  function openHostFromModal(sid) {
    showSevModal.value = false
    if (props.servers && props.servers.length > 0 && !props.servers.some(s => s.id === sid)) {
      toast.error(t('access_denied_node') || 'Access denied: You do not have permission for this asset.')
      return
    }
    emit('inspect-node', sid)
  }

  return {
    showSevModal,
    activeSev,
    historyProbe,
    showIgnoreModal,
    problemToIgnore,
    openSevModal,
    openProblemDetail,
    openIgnoreDialog,
    handleProblemAck,
    unignoreProblem,
    handleIgnored,
    openEndpointHistoryFromModal,
    openHostFromModal
  }
}
