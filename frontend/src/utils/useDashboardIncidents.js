import { ref } from 'vue'
import { useToast, confirmAction } from './useToast'

export function useDashboardIncidents(props, emit, t) {
  const toast = useToast()

  const showSevModal = ref(false)
  const activeSev = ref('danger')
  const showProblemDetailModal = ref(false)
  const selectedProblem = ref(null)
  const historyProbe = ref(null)
  const showIgnoreModal = ref(false)
  const problemToIgnore = ref(null)

  function openSevModal(sev) {
    activeSev.value = sev
    showSevModal.value = true
  }

  function openProblemDetail(p) {
    selectedProblem.value = p
    showProblemDetailModal.value = true
  }

  function openIgnoreDialog(p) {
    problemToIgnore.value = p
    showIgnoreModal.value = true
  }

  async function handleProblemAck(pid) {
    const token = localStorage.getItem('pantau_token')
    try {
      const res = await fetch(`/api/problems/${pid}/ack`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }
      })
      const data = await res.json()
      if (data.ok) {
        if (selectedProblem.value && selectedProblem.value.id === pid) {
          selectedProblem.value.acknowledged_by = data.acknowledged_by
          selectedProblem.value.acknowledged_at = data.acknowledged_at
        }
        emit('refresh-problems')
      } else {
        toast.error(data.detail || 'Failed to acknowledge incident')
      }
    } catch (err) {
      console.error('Failed to acknowledge problem:', err)
    }
  }

  async function unignoreProblem(pid) {
    const token = localStorage.getItem('pantau_token')
    try {
      const res = await fetch(`/api/problems/${pid}/unignore`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      })
      const data = await res.json()
      if (data.ok) emit('refresh-problems')
      else toast.error(data.detail || 'Failed to unignore incident')
    } catch (err) {
      console.error('Failed to unignore problem:', err)
    }
  }

  async function terminateSshSession(prob) {
    const ok = await confirmAction({
      title: 'Terminate SSH Session',
      message: 'Force-terminate this active SSH session now?',
      confirmText: 'Terminate',
      variant: 'danger',
    })
    if (!ok) return
    const token = localStorage.getItem('pantau_token')
    try {
      const res = await fetch(`/api/problems/${prob.id}/terminate-ssh`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      })
      const data = await res.json()
      if (data.ok) {
        toast.success(data.message || 'SSH session termination signal sent.')
        showProblemDetailModal.value = false
        emit('refresh-problems')
      } else {
        toast.error(data.detail || 'Failed to terminate SSH session.')
      }
    } catch (err) {
      console.error('Failed to terminate SSH session:', err)
    }
  }

  function handleIgnored(payload) {
    if (selectedProblem.value && payload && selectedProblem.value.id === payload.id) {
      selectedProblem.value = {
        ...selectedProblem.value,
        is_ignored: true,
        ignored_until: payload.ignored_until || null,
        ignored_reason: payload.ignored_reason ?? payload.reason ?? null,
      }
    }
    emit('refresh-problems')
  }

  function openEndpointHistoryFromModal(p) {
    showSevModal.value = false
    showProblemDetailModal.value = false
    if (p?.probe_id) {
      historyProbe.value = { id: p.probe_id, name: p.probe_name || p.hostname || 'Endpoint' }
    }
  }

  function openHostFromModal(sid) {
    showSevModal.value = false
    showProblemDetailModal.value = false
    if (props.servers && props.servers.length > 0 && !props.servers.some(s => s.id === sid)) {
      toast.error(t('access_denied_node') || 'Access denied: You do not have permission for this asset.')
      return
    }
    emit('inspect-node', sid)
  }

  return {
    showSevModal,
    activeSev,
    showProblemDetailModal,
    selectedProblem,
    historyProbe,
    showIgnoreModal,
    problemToIgnore,
    openSevModal,
    openProblemDetail,
    openIgnoreDialog,
    handleProblemAck,
    unignoreProblem,
    terminateSshSession,
    handleIgnored,
    openEndpointHistoryFromModal,
    openHostFromModal
  }
}
