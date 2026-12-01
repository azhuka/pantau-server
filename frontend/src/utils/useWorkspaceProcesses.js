import { ref, computed, watch, onMounted, onUnmounted } from 'vue'

/**
 * Manages running processes filtering, sorting, pagination, and signal action dropdowns.
 */
export function useWorkspaceProcesses({ props, emit }) {
  const search = ref('')
  const sortKey = ref('cpu')
  const sortAsc = ref(false)
  const currentPage = ref(1)
  const pageSize = ref(10)
  const openProcId = ref(null)
  const activeProc = ref(null)
  const dropdownStyle = ref({})

  watch(search, () => { currentPage.value = 1 })

  function toggleSort(key) {
    if (sortKey.value === key) sortAsc.value = !sortAsc.value
    else { sortKey.value = key; sortAsc.value = (key === 'pid' || key === 'user' || key === 'cmd') }
  }

  const isPaused = (p) => String(p?.state || '').toUpperCase().startsWith('T')

  function isProtected(p) {
    const pid = Number(p?.pid || 0)
    const cmd = String(p?.cmd || p?.command || '').toLowerCase()
    return pid <= 1 || ['sshd', 'ssh', 'agent_pantau', 'agent-pantau', 'pantau-server', 'systemd', 'init'].some(c => cmd.includes(c))
  }

  function stateLabel(p) {
    const ch = String(p?.state || 'S').toUpperCase().charAt(0)
    if (ch === 'T') return 'T (Paused)'
    if (ch === 'Z') return 'Z (Zombie)'
    return ch || 'S'
  }

  function stateTitle(p) {
    const ch = String(p?.state || 'S').toUpperCase().charAt(0)
    if (ch === 'R') return 'Running / Active'
    if (ch === 'T') return 'Stopped / Suspended (SIGSTOP)'
    if (ch === 'Z') return 'Zombie Process'
    return 'Sleeping / Waiting'
  }

  function stateBadgeClass(p) {
    const ch = String(p?.state || 'S').toUpperCase().charAt(0)
    if (ch === 'R') return 'bg-emerald-950 text-emerald-300 border border-emerald-800'
    if (ch === 'T') return 'bg-amber-950 text-amber-300 border border-amber-800'
    if (ch === 'Z') return 'bg-rose-950 text-rose-300 border border-rose-800'
    return 'bg-gray-800 text-gray-400 border border-gray-700'
  }

  function metricColor(val) {
    const n = Number(val || 0)
    if (n > 50) return 'text-rose-400'
    if (n > 20) return 'text-amber-300'
    return 'text-gray-200'
  }

  const closeDropdowns = () => { openProcId.value = null; activeProc.value = null }

  function toggleProcDropdown(p, event) {
    if (openProcId.value === p.pid) { closeDropdowns(); return }
    openProcId.value = p.pid
    activeProc.value = p
    if (event?.currentTarget) {
      const rect = event.currentTarget.getBoundingClientRect()
      const top = Math.min(rect.bottom + 4, window.innerHeight - 175)
      const left = Math.max(8, Math.min(rect.right - 205, window.innerWidth - 213))
      dropdownStyle.value = { position: 'fixed', top: `${top}px`, left: `${left}px`, width: '205px' }
    }
  }

  onMounted(() => {
    window.addEventListener('click', closeDropdowns)
    window.addEventListener('scroll', closeDropdowns, true)
    window.addEventListener('resize', closeDropdowns)
  })
  onUnmounted(() => {
    window.removeEventListener('click', closeDropdowns)
    window.removeEventListener('scroll', closeDropdowns, true)
    window.removeEventListener('resize', closeDropdowns)
  })

  function sendSignal(pid, signal, cmd) {
    closeDropdowns()
    const pname = (cmd || '').split(' ')[0].split('/').pop() || 'process'
    emit('kill-process', { pid, signal, pname })
  }

  const filteredProcesses = computed(() => {
    return (props.processes || []).filter(p => {
      if (!search.value.trim()) return true
      const q = search.value.toLowerCase()
      return String(p.pid).includes(q) || (p.user || '').toLowerCase().includes(q) || (p.cmd || p.command || '').toLowerCase().includes(q)
    }).sort((a, b) => {
      if (['pid', 'cpu', 'mem'].includes(sortKey.value)) {
        const va = Number(a[sortKey.value] ?? a[`${sortKey.value}_percent`] ?? 0)
        const vb = Number(b[sortKey.value] ?? b[`${sortKey.value}_percent`] ?? 0)
        return sortAsc.value ? (va - vb) : (vb - va)
      }
      const va = String(a[sortKey.value] || a.command || '').toLowerCase()
      const vb = String(b[sortKey.value] || b.command || '').toLowerCase()
      return sortAsc.value ? va.localeCompare(vb) : vb.localeCompare(va)
    })
  })

  const paginatedProcesses = computed(() => {
    if (pageSize.value === 'all') return filteredProcesses.value
    const limit = parseInt(pageSize.value, 10) || 10
    return filteredProcesses.value.slice((currentPage.value - 1) * limit, currentPage.value * limit)
  })

  return {
    search, currentPage, pageSize, openProcId, activeProc, dropdownStyle,
    toggleSort, isPaused, isProtected, stateLabel, stateTitle, stateBadgeClass,
    metricColor, toggleProcDropdown, sendSignal, filteredProcesses, paginatedProcesses,
  }
}
