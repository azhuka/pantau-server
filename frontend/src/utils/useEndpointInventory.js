import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from './api'
import { useToast, confirmAction } from './useToast'

/**
 * Manages endpoint probes inventory fetching, filtering, pagination, and actions.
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
  const currentPage = ref(1)
  const pageSize = ref(10)
  const historyTarget = ref(null)
  const openMenuProbe = ref(null)
  const menuStyle = ref({})

  const paginatedProbes = computed(() => {
    if (pageSize.value === 'all') return probes.value
    const size = Number(pageSize.value) || 10
    const start = (currentPage.value - 1) * size
    return probes.value.slice(start, start + size)
  })

  function statusBadgeClass(st) {
    if (st === 'up') return 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60'
    if (st === 'down') return 'bg-rose-950/80 text-rose-300 border border-rose-700/60'
    if (st === 'degraded') return 'bg-amber-950/80 text-amber-300 border border-amber-700/60'
    return 'bg-slate-800 text-slate-400 border border-slate-700'
  }

  async function fetchProbes() {
    loading.value = true
    try {
      const qs = new URLSearchParams()
      if (typeFilter.value !== 'all') qs.set('probe_type', typeFilter.value)
      if (statusFilter.value !== 'all') qs.set('status_filter', statusFilter.value)
      if (serverFilter.value !== 'all') qs.set('server_id', serverFilter.value)
      if (searchQuery.value.trim()) qs.set('search', searchQuery.value.trim())
      const res = await apiFetch(`/api/probes?${qs.toString()}`)
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to load endpoints')
      probes.value = data.probes || []
      serverOptions.value = data.servers || []
      summary.value = data.summary || summary.value
      emit('count-updated', summary.value.total || 0)
    } catch (err) {
      toast.error(err.message)
    } finally {
      loading.value = false
    }
  }

  function resetFilters() {
    searchQuery.value = ''
    typeFilter.value = 'all'
    statusFilter.value = 'all'
    serverFilter.value = 'all'
  }

  async function testNow(p) {
    try {
      const res = await apiFetch(`/api/probes/${p.id}/test`, { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Test failed')
      const r = data.result || {}
      toast.success(`${p.name}: ${(r.status || 'done').toUpperCase()} (${r.latency_ms ?? '-'} ms)`)
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    }
  }

  async function toggleProbe(p) {
    try {
      const res = await apiFetch(`/api/probes/${p.id}/toggle`, { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Toggle failed')
      toast.success(data.message)
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    }
  }

  async function deleteProbe(p) {
    const ok = await confirmAction(`Delete endpoint "${p.name}" and its check history?`)
    if (!ok) return
    try {
      const res = await apiFetch(`/api/probes/${p.id}`, { method: 'DELETE' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Delete failed')
      toast.success(data.message)
      await fetchProbes()
    } catch (err) {
      toast.error(err.message)
    }
  }

  function toggleDropdown(p, ev) {
    if (openMenuProbe.value?.id === p.id) { openMenuProbe.value = null; return }
    const rect = ev.currentTarget.getBoundingClientRect()
    const vh = window.innerHeight
    const vw = window.innerWidth
    const spaceBelow = vh - rect.bottom
    const isDropup = (spaceBelow < 223) && (rect.top > spaceBelow)
    const rightOffset = Math.max(8, vw - rect.right)
    menuStyle.value = isDropup
      ? { position: 'fixed', bottom: `${vh - rect.top + 4}px`, right: `${rightOffset}px` }
      : { position: 'fixed', top: `${rect.bottom + 4}px`, right: `${rightOffset}px` }
    openMenuProbe.value = p
  }

  const closeDropdown = () => { openMenuProbe.value = null }

  watch([typeFilter, statusFilter, serverFilter, searchQuery], () => { currentPage.value = 1; fetchProbes() })
  let probePollTimer = null
  onMounted(() => {
    fetchProbes()
    window.addEventListener('click', closeDropdown)
    probePollTimer = setInterval(() => { fetchProbes() }, 10000)
  })
  onUnmounted(() => {
    window.removeEventListener('click', closeDropdown)
    if (probePollTimer) clearInterval(probePollTimer)
  })

  return {
    probes, serverOptions, summary, loading, searchQuery, typeFilter, statusFilter, serverFilter,
    currentPage, pageSize, historyTarget, openMenuProbe, menuStyle, paginatedProbes,
    statusBadgeClass, fetchProbes, resetFilters, testNow, toggleProbe, deleteProbe,
    toggleDropdown, closeDropdown,
  }
}
