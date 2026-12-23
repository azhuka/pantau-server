import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from './api'
import { useToast, confirmAction } from './useToast'

/**
 * Manages endpoint probes inventory fetching, filtering, selection, and actions.
 */
export function useEndpointInventory({ emit }) {
  const toast = useToast()

  const probes = ref([])
  const serverOptions = ref([])
  const summary = ref({ total: 0, up: 0, down: 0, degraded: 0, paused: 0, avg_latency_ms: null, avg_uptime_24h: null })
  const loading = ref(false)
  const searchQuery = ref('')
  const typeFilter = ref('all')
  const statusFilter = ref('all')
  const serverFilter = ref('all')
  const selectedProbeId = ref(null)
  const testingId = ref(null)
  const togglingId = ref(null)

  const selectedProbe = computed(() => {
    if (!probes.value.length) return null
    return probes.value.find(p => p.id === selectedProbeId.value) || probes.value[0]
  })

  function selectProbe(p) {
    selectedProbeId.value = p?.id ?? null
  }

  function statusBadgeClass(st) {
    if (st === 'up') return 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60'
    if (st === 'down') return 'bg-rose-950/80 text-rose-300 border border-rose-700/60'
    if (st === 'degraded') return 'bg-amber-950/80 text-amber-300 border border-amber-700/60'
    return 'bg-slate-800 text-slate-400 border border-slate-700'
  }

  let fetchSeq = 0
  let searchTimer = null

  async function fetchProbes() {
    const mySeq = ++fetchSeq
    loading.value = true
    try {
      const qs = new URLSearchParams()
      if (typeFilter.value !== 'all') qs.set('probe_type', typeFilter.value)
      if (statusFilter.value !== 'all') qs.set('status_filter', statusFilter.value)
      if (serverFilter.value !== 'all') qs.set('server_id', serverFilter.value)
      if (searchQuery.value.trim()) qs.set('search', searchQuery.value.trim())
      const res = await apiFetch(`/api/probes?${qs.toString()}`)
      const data = await res.json()
      if (mySeq !== fetchSeq) return
      if (!res.ok) throw new Error(data.detail || 'Failed to load endpoints')
      probes.value = data.probes || []
      serverOptions.value = data.servers || []
      summary.value = data.summary || summary.value
      if (probes.value.length && !probes.value.some(p => p.id === selectedProbeId.value)) {
        selectedProbeId.value = probes.value[0].id
      }
      emit('count-updated', summary.value.total || 0)
    } catch (err) {
      if (mySeq === fetchSeq) toast.error(err.message)
    } finally {
      if (mySeq === fetchSeq) loading.value = false
    }
  }

  function resetFilters() {
    searchQuery.value = ''
    typeFilter.value = 'all'
    statusFilter.value = 'all'
    serverFilter.value = 'all'
  }

  async function testNow(p) {
    testingId.value = p.id
    try {
      const res = await apiFetch(`/api/probes/${p.id}/test`, { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Test failed')
      const r = data.result || {}
      toast.success(`${p.name}: ${(r.status || 'done').toUpperCase()} (${r.latency_ms ?? '-'} ms)`)
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    } finally {
      testingId.value = null
    }
  }

  async function toggleProbe(p) {
    togglingId.value = p.id
    try {
      const res = await apiFetch(`/api/probes/${p.id}/toggle`, { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Toggle failed')
      toast.success(data.message)
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    } finally {
      togglingId.value = null
    }
  }

  async function deleteProbe(p) {
    const ok = await confirmAction({
      title: 'Delete Endpoint',
      message: `Delete endpoint "${p.name}" and its check history?`,
      confirmText: 'Delete',
      variant: 'danger',
    })
    if (!ok) return
    try {
      const res = await apiFetch(`/api/probes/${p.id}`, { method: 'DELETE' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Delete failed')
      toast.success(data.message)
      if (selectedProbeId.value === p.id) selectedProbeId.value = null
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    }
  }

  watch([typeFilter, statusFilter, serverFilter], () => { fetchProbes() })
  watch(searchQuery, () => {
    if (searchTimer) clearTimeout(searchTimer)
    searchTimer = setTimeout(() => { fetchProbes() }, 250)
  })
  let probePollTimer = null
  onMounted(() => {
    fetchProbes()
    probePollTimer = setInterval(() => { fetchProbes() }, 10000)
  })
  onUnmounted(() => {
    if (probePollTimer) clearInterval(probePollTimer)
    if (searchTimer) clearTimeout(searchTimer)
    fetchSeq++
  })

  return {
    probes, serverOptions, summary, loading, searchQuery, typeFilter, statusFilter, serverFilter,
    selectedProbeId, selectedProbe, testingId, togglingId,
    selectProbe, statusBadgeClass, fetchProbes, resetFilters, testNow, toggleProbe, deleteProbe,
  }
}
