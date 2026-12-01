import { ref, computed, watch, onMounted, onUnmounted } from 'vue'

/**
 * Manages installed/upgradable packages filtering, sorting, pagination, and action dropdowns.
 */
export function useWorkspacePackages({ props, emit }) {
  const search = ref('')
  const typeFilter = ref('all')
  const statusFilter = ref('all')
  const sortCol = ref('')
  const sortDir = ref('asc')
  const currentPage = ref(1)
  const pageSize = ref(10)
  const menuTarget = ref(null)
  const dropdownPos = ref({ top: 0, left: 0 })

  watch([search, typeFilter, statusFilter], () => { currentPage.value = 1 })

  const isUpgradable = (pkg) => Boolean(pkg?.is_upgradable || pkg?.status === 'upgradable' || pkg?.candidate_version)

  const upgradableTotal = computed(() => {
    const fromList = (props.packagesList || []).filter(isUpgradable).length
    return Math.max(fromList, Number(props.server?.apt_upgradable || 0))
  })

  const filteredPackages = computed(() => {
    return (props.packagesList || []).filter(pkg => {
      if (typeFilter.value === 'user' && !pkg.is_user) return false
      if (typeFilter.value === 'system' && pkg.is_user) return false
      const st = (pkg.status || 'installed').toLowerCase()
      if (statusFilter.value === 'upgradable' && !isUpgradable(pkg)) return false
      else if (statusFilter.value === 'exited' && !st.startsWith('exited')) return false
      else if (['running', 'failed', 'inactive', 'installed'].includes(statusFilter.value) && st !== statusFilter.value) return false
      if (search.value.trim()) {
        const q = search.value.toLowerCase()
        const hay = `${pkg.name || ''} ${pkg.current_version || pkg.version || ''} ${pkg.candidate_version || ''} ${pkg.arch || ''} ${pkg.summary || ''} ${st}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  })

  const sortedPackages = computed(() => {
    const list = [...filteredPackages.value]
    if (!sortCol.value) return list
    const dir = sortDir.value === 'asc' ? 1 : -1
    return list.sort((a, b) => {
      if (sortCol.value === 'size_kb') return (Number(a.size_kb || 0) - Number(b.size_kb || 0)) * dir
      if (sortCol.value === 'is_user') return ((a.is_user ? 1 : 0) - (b.is_user ? 1 : 0)) * dir
      const va = String(a[sortCol.value] || '').toLowerCase()
      const vb = String(b[sortCol.value] || '').toLowerCase()
      return va.localeCompare(vb) * dir
    })
  })

  const paginatedPackages = computed(() => {
    if (pageSize.value === 'all') return sortedPackages.value
    const limit = parseInt(pageSize.value, 10) || 10
    const start = (currentPage.value - 1) * limit
    return sortedPackages.value.slice(start, start + limit)
  })

  function toggleSort(col) {
    if (sortCol.value === col) sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
    else { sortCol.value = col; sortDir.value = col === 'size_kb' ? 'desc' : 'asc' }
  }

  const sortIcon = (col) => (sortCol.value !== col ? '↕' : (sortDir.value === 'asc' ? '▲' : '▼'))

  function statusBadgeClass(st) {
    const s = (st || 'installed').toLowerCase()
    if (s === 'running') return 'bg-emerald-950/60 text-emerald-300 border-emerald-700/60'
    if (s.startsWith('exited')) return 'bg-cyan-950/60 text-cyan-300 border-cyan-700/60'
    if (s === 'failed') return 'bg-rose-950/60 text-rose-300 border-rose-700/60'
    if (s === 'inactive') return 'bg-amber-950/60 text-amber-300 border-amber-700/60'
    return 'bg-gray-900 text-gray-400 border-gray-700/60'
  }

  function formatSize(kb) {
    const n = Number(kb || 0)
    if (n >= 1024) return `${(n / 1024).toFixed(1)} MB`
    return n > 0 ? `${n} KB` : '-'
  }

  const dropdownStyle = computed(() => ({
    position: 'fixed', top: `${dropdownPos.value.top}px`, left: `${dropdownPos.value.left}px`, minWidth: '165px',
  }))

  function openMenu(pkg, event) {
    if (menuTarget.value?.name === pkg.name) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = { top: Math.min(rect.bottom + 4, window.innerHeight - 130), left: Math.max(8, rect.right - 165) }
    menuTarget.value = pkg
  }

  function act(eventName, pkgName) {
    menuTarget.value = null
    emit(eventName, pkgName)
  }

  const closeMenu = () => { menuTarget.value = null }
  onMounted(() => window.addEventListener('click', closeMenu))
  onUnmounted(() => window.removeEventListener('click', closeMenu))

  return {
    search, typeFilter, statusFilter, currentPage, pageSize, menuTarget,
    isUpgradable, upgradableTotal, filteredPackages, sortedPackages, paginatedPackages,
    toggleSort, sortIcon, statusBadgeClass, formatSize, dropdownStyle, openMenu, act,
  }
}
