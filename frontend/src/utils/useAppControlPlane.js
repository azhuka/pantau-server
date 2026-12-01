import { ref, onMounted, onUnmounted, computed, watch } from 'vue'

/**
 * Manages global NOC control-plane auth, polling, version sync, navigation, hotkeys, and workspace state.
 */
export function useAppControlPlane() {
  const activeTab = ref('dashboard')
  const workspaceServerId = ref(null)
  const isWorkspaceOpen = ref(false)
  const isWorkspaceMinimized = ref(false)
  const themeModalOpen = ref(false)
  const initialFloatingTool = ref(null)
  const probingNodeId = ref(null)

  const authChecking = ref(true)
  const currentUser = ref(null)
  const servers = ref([])
  const problems = ref([])

  let pollTimer = null
  let versionTimer = null
  let probeClearTimer = null
  let knownAppVersion = ''
  let pendingAppReload = false

  function onServerUpdated(updated) {
    if (!updated?.id) return
    const idx = servers.value.findIndex(s => s.id === updated.id)
    if (idx !== -1) servers.value[idx] = { ...servers.value[idx], ...updated }
  }

  async function checkAppVersionSync() {
    try {
      const res = await fetch('/api/system/version', { cache: 'no-store' })
      if (!res.ok) return
      const data = await res.json().catch(() => ({}))
      const ver = data?.version || data?.app_version || ''
      if (!ver) return
      if (!knownAppVersion) { knownAppVersion = ver; return }
      if (ver !== knownAppVersion) {
        if (!isWorkspaceOpen.value) window.location.reload()
        else pendingAppReload = true
      }
    } catch {}
  }

  watch(isWorkspaceOpen, (open) => {
    if (!open && pendingAppReload) window.location.reload()
  })

  const activeProblemsCount = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored).length)
  const activeSSHCount = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored && p.key.startsWith('ssh_active_session:')).length)
  const activeDangerIncidents = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored && (p.severity || '').toLowerCase() === 'danger'))

  const dangerBannerSummary = computed(() => {
    const list = activeDangerIncidents.value
    if (!list.length) return ''
    const top = list.slice(0, 2).map(p => `${p.hostname || 'Host'}: ${p.message}`)
    return list.length > 2 ? `${top.join(' | ')} (+${list.length - 2} more)` : top.join(' | ')
  })

  const workspaceHost = computed(() => {
    if (!workspaceServerId.value) return null
    return servers.value.find(s => s.id === workspaceServerId.value) || null
  })

  function canAccessTab(tab) {
    if (['dashboard', 'incidents', 'assets'].includes(tab)) return true
    if (tab === 'audit') return Boolean(currentUser.value?.is_master_admin || currentUser.value?.permissions?.can_audit)
    if (tab === 'settings') return Boolean(currentUser.value?.is_master_admin || currentUser.value?.permissions?.can_manage_users || currentUser.value?.permissions?.can_manage_viewers)
    return false
  }

  function handleNav(tab) {
    const target = canAccessTab(tab) ? tab : 'dashboard'
    activeTab.value = target
    window.location.hash = target
  }

  function syncTabFromHash() {
    const hash = window.location.hash.replace(/^#/, '')
    if (['dashboard', 'incidents', 'assets', 'audit', 'settings'].includes(hash)) handleNav(hash)
  }

  function openWorkspace(sid, tool = null) {
    if (typeof sid === 'object' && sid !== null) {
      const targetSid = sid.server_id || sid.id
      let targetTool = sid.tool || sid.tab || tool
      if (!targetTool && sid.problem) {
        const k = sid.problem.key || ''
        if (k.startsWith('service_down')) targetTool = 'services'
        else if (k.startsWith('ssh_')) targetTool = 'ssh'
        else if (k.startsWith('high_cpu') || k.startsWith('high_ram')) targetTool = 'processes'
        else if (k.startsWith('disk_') || k.startsWith('mount_')) targetTool = 'storage'
      }
      workspaceServerId.value = targetSid
      initialFloatingTool.value = targetTool
    } else {
      workspaceServerId.value = sid
      initialFloatingTool.value = tool
    }
    isWorkspaceOpen.value = true
    isWorkspaceMinimized.value = false
  }

  const minimizeWorkspace = () => { isWorkspaceMinimized.value = true }
  const restoreWorkspace = () => { isWorkspaceMinimized.value = false }
  const closeWorkspace = () => { isWorkspaceOpen.value = false; isWorkspaceMinimized.value = false; workspaceServerId.value = null }
  const onWorkspaceSwitchServer = (sid) => { workspaceServerId.value = sid }

  async function fetchServers() {
    const token = localStorage.getItem('pantau_token')
    if (!token) return
    try {
      const res = await fetch('/api/servers', { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) { const data = await res.json(); servers.value = data.servers || [] }
    } catch (err) { console.error('Fetch servers error:', err) }
  }

  async function fetchProblems() {
    const token = localStorage.getItem('pantau_token')
    if (!token) return
    try {
      const res = await fetch('/api/problems?active_only=true', { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) { const data = await res.json(); problems.value = data.problems || [] }
    } catch (err) { console.error('Fetch problems error:', err) }
  }

  async function handleProbeNode(sid) {
    probingNodeId.value = sid
    const token = localStorage.getItem('pantau_token')
    const headers = token ? { Authorization: `Bearer ${token}` } : {}
    try {
      await Promise.all([fetch(`/api/servers/${sid}`, { headers }), fetchServers(), fetchProblems()])
    } catch (err) {
      console.error('Probe node error:', err)
    } finally {
      if (probeClearTimer) clearTimeout(probeClearTimer)
      probeClearTimer = setTimeout(() => { probingNodeId.value = null; probeClearTimer = null }, 600)
    }
  }

  async function handleLogout() {
    const token = localStorage.getItem('pantau_token')
    if (token) {
      try { await fetch('/api/auth/logout', { method: 'POST', headers: { Authorization: `Bearer ${token}` } }) } catch (e) {}
    }
    localStorage.removeItem('pantau_token')
    currentUser.value = null
    servers.value = []
    problems.value = []
    activeTab.value = 'dashboard'
    window.location.hash = ''
    closeWorkspace()
  }

  function onLoggedIn(user) {
    currentUser.value = user
    if (!canAccessTab(activeTab.value)) handleNav('dashboard')
    fetchServers()
    fetchProblems()
  }

  function checkUrlStandalone() {
    const urlParams = new URLSearchParams(window.location.search)
    const standalone = urlParams.get('standalone')
    const sid = parseInt(urlParams.get('sid'))
    if (standalone && sid) openWorkspace(sid, standalone)
  }

  async function checkAuth() {
    authChecking.value = true
    const token = localStorage.getItem('pantau_token')
    if (!token) { currentUser.value = null; authChecking.value = false; return }
    try {
      const res = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) {
        currentUser.value = await res.json()
        if (!canAccessTab(activeTab.value)) handleNav('dashboard')
        fetchServers()
        fetchProblems()
        checkUrlStandalone()
      } else {
        localStorage.removeItem('pantau_token')
        currentUser.value = null
      }
    } catch (err) {
      console.error('Auth check error:', err)
      localStorage.removeItem('pantau_token')
      currentUser.value = null
    } finally {
      authChecking.value = false
    }
  }

  function handleGlobalKeydown(e) {
    if (!currentUser.value || (isWorkspaceOpen.value && !isWorkspaceMinimized.value)) return
    if (['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return
    const keyMap = { '1': 'dashboard', '2': 'incidents', '3': 'assets', '4': 'audit', '5': 'settings' }
    if (keyMap[e.key]) handleNav(keyMap[e.key])
  }

  onMounted(() => {
    document.documentElement.setAttribute('data-theme', localStorage.getItem('pantau_theme') || 'dark')
    document.documentElement.setAttribute('data-accent', localStorage.getItem('pantau_accent') || 'cyan')
    document.documentElement.setAttribute('data-density', localStorage.getItem('pantau_density') || 'compact')
    syncTabFromHash()
    window.addEventListener('hashchange', syncTabFromHash)
    checkAuth()
    window.addEventListener('keydown', handleGlobalKeydown)
    pollTimer = setInterval(() => {
      if (currentUser.value) { fetchServers(); fetchProblems() }
    }, 3000)
    checkAppVersionSync()
    versionTimer = setInterval(checkAppVersionSync, 20000)
  })

  onUnmounted(() => {
    window.removeEventListener('hashchange', syncTabFromHash)
    window.removeEventListener('keydown', handleGlobalKeydown)
    if (pollTimer) clearInterval(pollTimer)
    if (versionTimer) clearInterval(versionTimer)
    if (probeClearTimer) clearTimeout(probeClearTimer)
  })

  return {
    activeTab, workspaceServerId, isWorkspaceOpen, isWorkspaceMinimized, themeModalOpen,
    initialFloatingTool, probingNodeId, authChecking, currentUser, servers, problems,
    activeProblemsCount, activeSSHCount, activeDangerIncidents, dangerBannerSummary, workspaceHost,
    canAccessTab, handleNav, openWorkspace, minimizeWorkspace, restoreWorkspace, closeWorkspace,
    onWorkspaceSwitchServer, onServerUpdated, handleProbeNode, handleLogout, onLoggedIn,
    fetchServers, fetchProblems,
  }
}
