import { ref, computed, watch, onMounted, onUnmounted } from 'vue'

/**
 * Manages listening ports filtering, sorting, pagination, and port/firewall action menus.
 */
export function useWorkspacePorts({ props, emit }) {
  const protoFilter = ref('')
  const accessFilter = ref('')
  const search = ref('')
  const sortKey = ref('port')
  const sortAsc = ref(true)
  const currentPage = ref(1)
  const pageSize = ref(10)
  const menuTarget = ref(null)
  const dropdownPos = ref({ top: 0, left: 0 })

  watch([protoFilter, accessFilter, search], () => { currentPage.value = 1 })

  function isPublicPort(pt) {
    if (typeof pt.is_public === 'boolean') return pt.is_public
    const ip = String(pt.ip || pt.bind || pt.address || '')
    return !(pt.is_loopback || ip.startsWith('127.') || ip === '::1')
  }

  const publicCount = computed(() => (props.ports || []).filter(isPublicPort).length)

  function isPortMonitored(pt) {
    const p = Number(pt?.port)
    return Boolean(p && (props.monitoredServices || []).some(ms => Number(ms.port) === p))
  }

  function toggleSort(key) {
    if (sortKey.value === key) sortAsc.value = !sortAsc.value
    else { sortKey.value = key; sortAsc.value = true }
  }

  function isMgmtPort(pt) {
    const p = Number(pt.port)
    return p === 22 || p === 8400
  }

  function isCriticalProc(pt) {
    const pid = Number(pt.pid || 0)
    const pname = String(pt.pname || pt.proc || '').toLowerCase()
    return pid <= 1 || ['sshd', 'ssh', 'systemd', 'pantau-server', 'agent_pantau', 'agent-pantau'].some(c => pname.includes(c))
  }

  const filteredPorts = computed(() => {
    return (props.ports || []).filter(pt => {
      if (protoFilter.value && (pt.proto || '').toLowerCase() !== protoFilter.value) return false
      if (accessFilter.value === 'public' && !isPublicPort(pt)) return false
      if (accessFilter.value === 'local' && isPublicPort(pt)) return false
      if (search.value.trim()) {
        const q = search.value.toLowerCase()
        const hay = `${pt.proto || ''} ${pt.port || ''} ${pt.ip || pt.bind || ''} ${pt.proc || pt.service || pt.process || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    }).sort((a, b) => {
      if (sortKey.value === 'port') return sortAsc.value ? (Number(a.port) - Number(b.port)) : (Number(b.port) - Number(a.port))
      if (sortKey.value === 'access') {
        const va = isPublicPort(a) ? 0 : 1
        const vb = isPublicPort(b) ? 0 : 1
        return sortAsc.value ? (va - vb) : (vb - va)
      }
      const va = String(a[sortKey.value] || '').toLowerCase()
      const vb = String(b[sortKey.value] || '').toLowerCase()
      return sortAsc.value ? va.localeCompare(vb) : vb.localeCompare(va)
    })
  })

  const paginatedPorts = computed(() => {
    if (pageSize.value === 'all') return filteredPorts.value
    const limit = parseInt(pageSize.value, 10) || 10
    return filteredPorts.value.slice((currentPage.value - 1) * limit, currentPage.value * limit)
  })

  const dropdownStyle = computed(() => ({
    position: 'fixed', top: `${dropdownPos.value.top}px`, left: `${dropdownPos.value.left}px`, width: '205px',
  }))

  function openMenu(pt, event) {
    if (menuTarget.value === pt) { menuTarget.value = null; return }
    const rect = event.currentTarget.getBoundingClientRect()
    dropdownPos.value = {
      top: Math.min(rect.bottom + 4, window.innerHeight - 160),
      left: Math.max(8, Math.min(rect.right - 205, window.innerWidth - 213)),
    }
    menuTarget.value = pt
  }

  function monitorPort(pt) {
    menuTarget.value = null
    const pname = String(pt.pname || pt.proc || `port-${pt.port}`).split(' ')[0]
    emit('monitor-port', { service_name: pname, port: Number(pt.port), process_name: pname })
  }

  function terminatePid(pt) {
    menuTarget.value = null
    emit('kill-process', { pid: Number(pt.pid), signal: 'SIGTERM', pname: pt.pname || pt.proc || '' })
  }

  function toggleFirewallPort(pt, rule) {
    menuTarget.value = null
    emit('firewall-port', { port: `${pt.port}/${(pt.proto || 'tcp').toLowerCase()}`, rule })
  }

  const closeMenu = () => { menuTarget.value = null }
  onMounted(() => document.addEventListener('click', closeMenu))
  onUnmounted(() => document.removeEventListener('click', closeMenu))

  return {
    protoFilter, accessFilter, search, currentPage, pageSize, menuTarget,
    publicCount, filteredPorts, paginatedPorts, dropdownStyle,
    isPublicPort, isPortMonitored, toggleSort, isMgmtPort, isCriticalProc,
    openMenu, monitorPort, terminatePid, toggleFirewallPort,
  }
}
