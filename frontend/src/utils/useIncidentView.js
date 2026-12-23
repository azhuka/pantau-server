import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { apiFetch } from './api'
import { useToast } from './useToast'
import { isViewerUser } from './formatters'
import { setThresholds } from './useThresholds'
import { useControlPlaneStore } from '../stores/controlPlane'

/**
 * Manages active/resolved incidents fetching, polling, ack/unignore actions, and thresholds.
 */
export function useIncidentView({ props, emit }) {
  const toast = useToast()
  const store = useControlPlaneStore()

  const activeProblems = ref([])
  const resolvedProblems = ref([])
  const potentialRisks = ref([])
  const stats = ref({ active: {}, resolved: {} })
  const thresholds = ref({})
  const resolvedPeriod = ref('24h')
  const resolvedStartDate = ref('')
  const resolvedEndDate = ref('')
  const loading = ref(false)

  const showIgnoreModal = ref(false)
  const selectedProblem = ref(null)
  const showThresholdModal = ref(false)
  const showAutoFixModal = ref(false)
  const autoFixPolicy = ref({})
  const historyProbe = ref(null)
  const activeNetworkDeviceId = ref(null)

  const canManageThresholds = computed(() => !isViewerUser(props.currentUser))

  async function fetchActiveProblems() {
    try {
      const res = await apiFetch('/api/problems?active_only=true')
      const data = await res.json()
      if (data.ok) activeProblems.value = data.problems || []
    } catch (err) { console.error('fetchActiveProblems error:', err) }
  }

  async function fetchResolvedProblems() {
    try {
      const params = new URLSearchParams({
        active_only: 'false',
        period: resolvedPeriod.value || '24h',
        limit: '300',
      })
      if (resolvedStartDate.value) params.set('start_date', resolvedStartDate.value)
      if (resolvedEndDate.value) params.set('end_date', resolvedEndDate.value)
      const res = await apiFetch(`/api/problems?${params.toString()}`)
      const data = await res.json()
      if (data.ok) resolvedProblems.value = data.problems || []
    } catch (err) { console.error('fetchResolvedProblems error:', err) }
  }

  async function fetchStats() {
    try {
      const res = await apiFetch('/api/problems/stats')
      const data = await res.json()
      if (data.ok) stats.value = data
    } catch (err) { console.error('fetchStats error:', err) }
  }

  async function fetchThresholds() {
    try {
      const res = await apiFetch('/api/problems/thresholds')
      const data = await res.json()
      if (data.ok) {
        thresholds.value = data.thresholds || {}
        setThresholds(thresholds.value)
      }
    } catch (err) { console.error('fetchThresholds error:', err) }
  }

  async function fetchAutoFixPolicy() {
    try {
      const res = await apiFetch('/api/problems/auto-fix-policy')
      const data = await res.json()
      if (data.ok) autoFixPolicy.value = data.policy || {}
    } catch (err) { console.error('fetchAutoFixPolicy error:', err) }
  }

  async function fetchPotentialRisks() {
    try {
      const res = await apiFetch('/api/problems/risks')
      const data = await res.json()
      if (data.ok) potentialRisks.value = data.risks || []
    } catch (err) { console.error('fetchPotentialRisks error:', err) }
  }

  async function refreshAll() {
    loading.value = true
    await Promise.allSettled([fetchActiveProblems(), fetchResolvedProblems(), fetchStats(), fetchThresholds(), fetchAutoFixPolicy(), fetchPotentialRisks()])
    loading.value = false
  }

  async function handleAck(probId) {
    try {
      const res = await apiFetch(`/api/problems/${probId}/ack`, { method: 'POST' })
      const data = await res.json()
      if (data.ok) {
        const idx = activeProblems.value.findIndex(p => p.id === probId)
        if (idx !== -1) {
          activeProblems.value[idx].acknowledged_by = data.acknowledged_by
          activeProblems.value[idx].acknowledged_at = data.acknowledged_at
        }
      } else toast.error(data.detail || 'Failed to acknowledge incident')
    } catch (err) {
      console.error('Error acknowledging incident:', err)
      toast.error('Failed to acknowledge incident: network error')
    }
  }

  async function handleUnignore(probId) {
    try {
      const res = await apiFetch(`/api/problems/${probId}/unignore`, { method: 'POST' })
      const data = await res.json()
      if (data.ok) await refreshAll()
      else toast.error(data.detail || 'Failed to cancel ignore incident')
    } catch (err) {
      console.error('Error unignoring incident:', err)
      toast.error('Failed to cancel ignore incident: network error')
    }
  }

  function openIgnoreModal(prob) {
    selectedProblem.value = prob
    showIgnoreModal.value = true
  }

  const onIgnored = () => refreshAll()
  const onThresholdsSaved = (newTh) => {
    thresholds.value = newTh
    setThresholds(newTh)
  }
  const onAutoFixPolicySaved = (newPol) => { autoFixPolicy.value = newPol; fetchActiveProblems() }

  async function handleRunAutoFix(prob) {
    if (!prob?.id) return
    try {
      const res = await apiFetch(`/api/problems/${prob.id}/auto-fix`, { method: 'POST' })
      const data = await res.json()
      if (res.ok && data.ok) {
        toast.success(data.message || 'Auto-Fix queued')
        await fetchActiveProblems()
      } else {
        toast.error(data.detail || 'Failed to run Auto-Fix')
      }
    } catch (err) {
      toast.error(`Error: ${err.message}`)
    }
  }

  async function handleDismissRisk(risk) {
    if (!risk?.server_id || !risk?.risk_key) return
    try {
      const res = await apiFetch('/api/problems/risks/dismiss', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ server_id: risk.server_id, risk_key: risk.risk_key, hours: 24 }),
      })
      const data = await res.json()
      if (res.ok && data.ok) {
        potentialRisks.value = potentialRisks.value.filter(
          (item) => !(item.server_id === risk.server_id && item.risk_key === risk.risk_key)
        )
        toast.success(data.message || 'Early warning snoozed for 24h')
      } else {
        toast.error(data.detail || 'Failed to dismiss early warning')
      }
    } catch (err) {
      toast.error(`Error: ${err.message}`)
    }
  }

  function handleOpenWorkspace(payload) {
    if (payload?.problem?.probe_id && !payload?.forceServer) {
      historyProbe.value = {
        id: payload.problem.probe_id,
        name: payload.problem.probe_name || payload.problem.hostname || 'Endpoint',
      }
      return
    }
    if (payload?.problem?.network_device_id && !payload?.forceServer) {
      activeNetworkDeviceId.value = payload.problem.network_device_id
      return
    }
    if (!payload?.server_id) return
    emit('open-workspace', payload)
  }

  function openIncidentDetail(prob) {
    store.openIncidentDetail(prob, { onRefresh: refreshAll })
  }

  watch([resolvedPeriod, resolvedStartDate, resolvedEndDate], ([p, s, e]) => {
    if (p === 'custom' && !s && !e) return
    fetchResolvedProblems()
  })

  let incPollTimer = null
  let incTickCount = 0

  onMounted(() => {
    refreshAll()
    incPollTimer = setInterval(() => {
      incTickCount += 1
      fetchActiveProblems()
      fetchStats()
      if (incTickCount % 3 === 0) { fetchResolvedProblems(); fetchPotentialRisks() }
    }, 5000)
  })

  onUnmounted(() => {
    if (incPollTimer) clearInterval(incPollTimer)
  })

  return {
    activeProblems, resolvedProblems, potentialRisks, stats, thresholds, autoFixPolicy,
    resolvedPeriod, resolvedStartDate, resolvedEndDate, loading,
    showIgnoreModal, selectedProblem, showThresholdModal, showAutoFixModal, historyProbe, activeNetworkDeviceId, canManageThresholds,
    refreshAll, handleAck, handleUnignore, openIgnoreModal, onIgnored, onThresholdsSaved, onAutoFixPolicySaved, handleRunAutoFix, handleDismissRisk, handleOpenWorkspace, openIncidentDetail,
  }
}
