import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiFetch } from '../utils/api'
import { formatIncidentMessage } from '../utils/formatters'
import type { ProblemItem, ServerItem, TabName, User, WorkspaceOpenPayload } from '../types/api'

export const useControlPlaneStore = defineStore('controlPlane', () => {
  const workspaceServerId = ref<number | null>(null)
  const isWorkspaceOpen = ref(false)
  const isWorkspaceMinimized = ref(false)
  const themeModalOpen = ref(false)
  const initialFloatingTool = ref<string | null>(null)
  const probingNodeId = ref<number | null>(null)
  const incidentDetailProblem = ref<ProblemItem | null>(null)
  const incidentDetailInsideWorkspace = ref(false)
  const incidentDetailOnRefresh = ref<(() => void) | null>(null)

  const authChecking = ref(true)
  const appVersion = ref('')
  const currentUser = ref<User | null>(null)
  const servers = ref<ServerItem[]>([])
  const problems = ref<ProblemItem[]>([])

  let pollTimer: ReturnType<typeof setInterval> | null = null
  let versionTimer: ReturnType<typeof setInterval> | null = null
  let probeClearTimer: ReturnType<typeof setTimeout> | null = null
  let knownAppVersion = ''
  let pendingAppReload = false

  const activeProblemsCount = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored).length)
  const activeSSHCount = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored && p.key.startsWith('ssh_active_session:')).length)
  const activeDangerIncidents = computed(() => problems.value.filter(p => p.is_active && !p.is_ignored && (p.severity || '').toLowerCase() === 'danger'))

  const dangerBannerSummary = computed(() => {
    const list = activeDangerIncidents.value
    if (!list.length) return ''
    const top = list.slice(0, 2).map(p => `${p.hostname || 'Host'}: ${formatIncidentMessage(p)}`)
    return list.length > 2 ? `${top.join(' | ')} (+${list.length - 2} more)` : top.join(' | ')
  })

  const workspaceHost = computed(() => {
    if (!workspaceServerId.value) return null
    return servers.value.find(s => s.id === workspaceServerId.value) || null
  })

  function canAccessTab(tab: string): boolean {
    if (['dashboard', 'incidents', 'assets'].includes(tab)) return true
    if (tab === 'audit') return Boolean(currentUser.value?.is_master_admin || currentUser.value?.permissions?.can_audit)
    if (tab === 'settings') return Boolean(currentUser.value?.is_master_admin || currentUser.value?.permissions?.can_manage_users || currentUser.value?.permissions?.can_manage_viewers)
    return false
  }

  function onServerUpdated(updated: Partial<ServerItem> & { id?: number }) {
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
      appVersion.value = ver
      if (!knownAppVersion) { knownAppVersion = ver; return }
      if (ver !== knownAppVersion) {
        if (!isWorkspaceOpen.value) window.location.reload()
        else pendingAppReload = true
      }
    } catch (err) {
      console.warn('Version sync check failed:', err)
    }
  }

  function openWorkspace(sid: number | WorkspaceOpenPayload, tool: string | null = null) {
    if (typeof sid === 'object' && sid !== null) {
      const targetSid = sid.server_id || sid.id || null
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
  const closeWorkspace = () => {
    isWorkspaceOpen.value = false
    isWorkspaceMinimized.value = false
    workspaceServerId.value = null
    if (pendingAppReload) window.location.reload()
  }
  const onWorkspaceSwitchServer = (sid: number) => { workspaceServerId.value = sid }

  function openIncidentDetail(
    problem: ProblemItem,
    options?: { insideWorkspace?: boolean; onRefresh?: () => void },
  ) {
    if (!problem) return
    incidentDetailProblem.value = problem
    incidentDetailInsideWorkspace.value = Boolean(options?.insideWorkspace)
    incidentDetailOnRefresh.value = options?.onRefresh || null
  }

  function closeIncidentDetail() {
    incidentDetailProblem.value = null
    incidentDetailInsideWorkspace.value = false
    incidentDetailOnRefresh.value = null
  }

  let fetchGen = 0
  let serversController: AbortController | null = null
  let problemsController: AbortController | null = null

  async function fetchServers() {
    if (!currentUser.value) return
    const gen = fetchGen
    if (serversController) serversController.abort()
    serversController = new AbortController()
    try {
      const res = await apiFetch('/api/servers', { signal: serversController.signal })
      if (res.status === 401 || res.status === 403) {
        currentUser.value = null; servers.value = []; problems.value = []
        return
      }
      if (res.ok && gen === fetchGen && currentUser.value) {
        const data = await res.json()
        if (gen === fetchGen && currentUser.value) servers.value = data.servers || []
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') console.error('Fetch servers error:', err)
    }
  }

  async function fetchProblems() {
    if (!currentUser.value) return
    const gen = fetchGen
    if (problemsController) problemsController.abort()
    problemsController = new AbortController()
    try {
      const res = await apiFetch('/api/problems?active_only=true', { signal: problemsController.signal })
      if (res.status === 401 || res.status === 403) {
        currentUser.value = null; servers.value = []; problems.value = []
        return
      }
      if (res.ok && gen === fetchGen && currentUser.value) {
        const data = await res.json()
        if (gen === fetchGen && currentUser.value) problems.value = data.problems || []
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') console.error('Fetch problems error:', err)
    }
  }

  async function handleProbeNode(sid: number) {
    probingNodeId.value = sid
    try {
      await Promise.all([apiFetch(`/api/servers/${sid}`), fetchServers(), fetchProblems()])
    } catch (err) {
      console.error('Probe node error:', err)
    } finally {
      if (probeClearTimer) clearTimeout(probeClearTimer)
      probeClearTimer = setTimeout(() => { probingNodeId.value = null; probeClearTimer = null }, 600)
    }
  }

  async function handleLogout(navigateTo?: (tab: TabName) => void) {
    fetchGen++
    if (serversController) { serversController.abort(); serversController = null }
    if (problemsController) { problemsController.abort(); problemsController = null }
    try { await apiFetch('/api/auth/logout', { method: 'POST' }) } catch {}
    currentUser.value = null
    servers.value = []
    problems.value = []
    closeWorkspace()
    closeIncidentDetail()
    if (navigateTo) navigateTo('dashboard')
  }

  function onLoggedIn(user: User) {
    currentUser.value = user
    fetchServers()
    fetchProblems()
  }

  function checkUrlStandalone() {
    const urlParams = new URLSearchParams(window.location.search)
    const standalone = urlParams.get('standalone')
    const sid = parseInt(urlParams.get('sid') || '', 10)
    if (standalone && sid) openWorkspace(sid, standalone)
  }

  async function checkAuth() {
    authChecking.value = true
    try {
      const res = await apiFetch('/api/auth/me')
      if (res.ok) {
        currentUser.value = await res.json()
        fetchServers()
        fetchProblems()
        checkUrlStandalone()
      } else if (res.status === 401 || res.status === 403) {
        currentUser.value = null
      }
    } catch (err) {
      console.error('Auth check error:', err)
    } finally {
      authChecking.value = false
    }
  }

  function startPolling() {
    stopPolling()
    pollTimer = setInterval(() => {
      if (currentUser.value) { fetchServers(); fetchProblems() }
    }, 3000)
    checkAppVersionSync()
    versionTimer = setInterval(checkAppVersionSync, 20000)
  }

  function stopPolling() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
    if (versionTimer) { clearInterval(versionTimer); versionTimer = null }
    if (probeClearTimer) { clearTimeout(probeClearTimer); probeClearTimer = null }
  }

  return {
    workspaceServerId, isWorkspaceOpen, isWorkspaceMinimized, themeModalOpen,
    initialFloatingTool, probingNodeId, incidentDetailProblem, incidentDetailInsideWorkspace, incidentDetailOnRefresh,
    authChecking, appVersion, currentUser, servers, problems,
    activeProblemsCount, activeSSHCount, activeDangerIncidents, dangerBannerSummary, workspaceHost,
    canAccessTab, onServerUpdated, openWorkspace, minimizeWorkspace, restoreWorkspace, closeWorkspace,
    onWorkspaceSwitchServer, openIncidentDetail, closeIncidentDetail,
    fetchServers, fetchProblems, handleProbeNode, handleLogout, onLoggedIn,
    checkAuth, startPolling, stopPolling,
  }
})
