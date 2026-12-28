import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiFetch } from '../utils/api'
import { isSoundAlertEnabled, playNotificationSound } from '../utils/notificationSound'
import { formatIncidentMessage } from '../utils/formatters'
import type { MessagePopupItem, OperatorMessageItem, ProblemItem, ServerItem, TabName, User, WorkspaceOpenPayload } from '../types/api'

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
  const messages = ref<OperatorMessageItem[]>([])
  const messageBoxOpen = ref(false)
  const messagePopups = ref<MessagePopupItem[]>([])
  const requestedAssetCategory = ref<'servers' | 'endpoints' | 'network' | null>(null)

  let pollTimer: ReturnType<typeof setInterval> | null = null
  let versionTimer: ReturnType<typeof setInterval> | null = null
  let probeClearTimer: ReturnType<typeof setTimeout> | null = null
  let knownAppVersion = ''
  let pendingAppReload = false
  let messagesInitialized = false
  let lastSeenMessageId = 0
  let nextPopupSeq = 1
  const popupTimers = new Map<number, ReturnType<typeof setTimeout>>()

  const unreadMessagesCount = computed(() => messages.value.filter(m => !m.is_read).length)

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

  function onServerUpdated(updated?: Partial<ServerItem> & { id?: number }) {
    if (!updated?.id) {
      void fetchServers()
      return
    }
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
  let messagesController: AbortController | null = null
  let serversInFlight = false
  let problemsInFlight = false

  function resetSessionState() {
    fetchGen++
    serversInFlight = false
    problemsInFlight = false
    if (serversController) { serversController.abort(); serversController = null }
    if (problemsController) { problemsController.abort(); problemsController = null }
    if (messagesController) { messagesController.abort(); messagesController = null }
    currentUser.value = null
    servers.value = []
    problems.value = []
    messages.value = []
    messageBoxOpen.value = false
    messagesInitialized = false
    lastSeenMessageId = 0
    clearAllMessagePopups()
    closeWorkspace()
    closeIncidentDetail()
  }

  async function fetchServers() {
    if (!currentUser.value || serversInFlight) return
    const gen = fetchGen
    serversInFlight = true
    serversController = new AbortController()
    try {
      const res = await apiFetch('/api/servers', { signal: serversController.signal })
      if (res.status === 401 || res.status === 403) {
        resetSessionState()
        return
      }
      if (res.ok && gen === fetchGen && currentUser.value) {
        const data = await res.json()
        if (gen === fetchGen && currentUser.value) servers.value = data.servers || []
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') console.error('Fetch servers error:', err)
    } finally {
      if (gen === fetchGen) serversInFlight = false
    }
  }

  async function fetchProblems() {
    if (!currentUser.value || problemsInFlight) return
    const gen = fetchGen
    problemsInFlight = true
    problemsController = new AbortController()
    try {
      const res = await apiFetch('/api/problems?active_only=true', { signal: problemsController.signal })
      if (res.status === 401 || res.status === 403) {
        resetSessionState()
        return
      }
      if (res.ok && gen === fetchGen && currentUser.value) {
        const data = await res.json()
        if (gen === fetchGen && currentUser.value) problems.value = data.problems || []
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') console.error('Fetch problems error:', err)
    } finally {
      if (gen === fetchGen) problemsInFlight = false
    }
  }

  function dismissMessagePopup(popupId: number) {
    const timer = popupTimers.get(popupId)
    if (timer) {
      clearTimeout(timer)
      popupTimers.delete(popupId)
    }
    messagePopups.value = messagePopups.value.filter(p => p.id !== popupId)
  }

  function clearAllMessagePopups() {
    for (const timer of popupTimers.values()) clearTimeout(timer)
    popupTimers.clear()
    messagePopups.value = []
  }

  function pushMessagePopup(priority: 'important' | 'normal') {
    if (messagePopups.value.some(p => p.priority === priority)) return
    const popupId = nextPopupSeq++
    const label = priority === 'important'
      ? 'Urgent message received. Check your message box immediately.'
      : 'New message received. Please check your message box.'
    messagePopups.value.push({ id: popupId, priority, label })
    const timer = setTimeout(() => dismissMessagePopup(popupId), 60000)
    popupTimers.set(popupId, timer)
  }

  async function fetchMessages() {
    if (!currentUser.value) return
    const gen = fetchGen
    if (messagesController) messagesController.abort()
    messagesController = new AbortController()
    try {
      const res = await apiFetch('/api/messages', { signal: messagesController.signal })
      if (res.status === 401 || res.status === 403) {
        resetSessionState()
        return
      }
      if (res.ok && gen === fetchGen && currentUser.value) {
        const data = await res.json()
        const list: OperatorMessageItem[] = data.messages || []
        messages.value = list
        const maxId = list.reduce((acc, m) => (m.id > acc ? m.id : acc), 0)
        if (!messagesInitialized) {
          messagesInitialized = true
          lastSeenMessageId = maxId
          return
        }
        const newUnread = list.filter(m => m.id > lastSeenMessageId && !m.is_read)
        if (maxId > lastSeenMessageId) lastSeenMessageId = maxId
        if (newUnread.some(m => m.priority === 'important')) {
          pushMessagePopup('important')
          if (isSoundAlertEnabled()) playNotificationSound('important')
        } else if (newUnread.length > 0) {
          pushMessagePopup('normal')
          if (isSoundAlertEnabled()) playNotificationSound('normal')
        }
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') console.error('Fetch messages error:', err)
    }
  }

  async function markMessageRead(id: number) {
    const target = messages.value.find(m => m.id === id)
    if (!target || target.is_read || currentUser.value?.is_viewer) return
    target.is_read = true
    try {
      const res = await apiFetch(`/api/messages/${id}/read`, { method: 'POST' })
      if (!res.ok) await fetchMessages()
    } catch {
      await fetchMessages()
    }
  }

  async function markAllMessagesRead() {
    if (currentUser.value?.is_viewer) return
    const res = await apiFetch('/api/messages/read-all', { method: 'POST' })
    if (res.ok) messages.value = messages.value.map(m => ({ ...m, is_read: true }))
  }

  async function deleteMessage(id: number) {
    if (currentUser.value?.is_viewer) return
    const res = await apiFetch(`/api/messages/${id}`, { method: 'DELETE' })
    if (res.ok) messages.value = messages.value.filter(m => m.id !== id)
  }

  async function clearAllMessages() {
    if (currentUser.value?.is_viewer) return
    const res = await apiFetch('/api/messages/clear', { method: 'DELETE' })
    if (res.ok) messages.value = []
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
    serversInFlight = false
    problemsInFlight = false
    if (serversController) { serversController.abort(); serversController = null }
    if (problemsController) { problemsController.abort(); problemsController = null }
    if (messagesController) { messagesController.abort(); messagesController = null }
    try { await apiFetch('/api/auth/logout', { method: 'POST' }) } catch {}
    resetSessionState()
    if (navigateTo) navigateTo('dashboard')
  }

  function onLoggedIn(user: User) {
    currentUser.value = user
    fetchServers()
    fetchProblems()
    fetchMessages()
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
        fetchMessages()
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
      if (currentUser.value) { fetchServers(); fetchProblems(); fetchMessages() }
    }, 3000)
    checkAppVersionSync()
    versionTimer = setInterval(checkAppVersionSync, 20000)
  }

  function stopPolling() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
    if (versionTimer) { clearInterval(versionTimer); versionTimer = null }
    if (probeClearTimer) { clearTimeout(probeClearTimer); probeClearTimer = null }
    clearAllMessagePopups()
  }

  return {
    workspaceServerId, isWorkspaceOpen, isWorkspaceMinimized, themeModalOpen,
    initialFloatingTool, probingNodeId, incidentDetailProblem, incidentDetailInsideWorkspace, incidentDetailOnRefresh,
    authChecking, appVersion, currentUser, servers, problems, messages, unreadMessagesCount,
    messageBoxOpen, messagePopups, requestedAssetCategory,
    activeProblemsCount, activeSSHCount, activeDangerIncidents, dangerBannerSummary, workspaceHost,
    canAccessTab, onServerUpdated, openWorkspace, minimizeWorkspace, restoreWorkspace, closeWorkspace,
    onWorkspaceSwitchServer, openIncidentDetail, closeIncidentDetail,
    fetchServers, fetchProblems, fetchMessages, markMessageRead, markAllMessagesRead, deleteMessage, clearAllMessages,
    dismissMessagePopup, handleProbeNode, handleLogout, onLoggedIn,
    checkAuth, startPolling, stopPolling,
  }
})
