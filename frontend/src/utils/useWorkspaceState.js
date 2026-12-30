import { ref, computed } from 'vue'
import { apiFetch } from './api'
import { isViewerUser } from './formatters'
import { useToast } from './useToast'

export function useWorkspaceState({ props, currentServerId, hostSearchQuery, activeSubTab = null, t }) {
  const toast = useToast()
  const loading = ref(false)
  const server = ref(null)
  const servicesList = ref([])
  const monitoredServicesList = ref([])
  const processesList = ref([])
  const portsList = ref([])
  const accountsList = ref([])
  const groupsList = ref([])
  const serverProblems = ref([])
  const firewallData = ref({ status: 'unknown', rules: [] })
  const cronData = ref({ jobs: [] })
  const packagesList = ref([])
  const sslCertsList = ref([])
  const logsList = ref([])
  const availableLogsList = ref([])
  const fimPathsList = ref([])
  const fimEventsList = ref([])
  const securityScanData = ref({ host_posture: {}, ignored_checks: [] })

  const userPerms = computed(() => {
    if (!props.currentUser) return {}
    if (props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') {
      return {
        can_terminal: true, can_server_control: true, can_manage_servers: true,
        can_services: true, can_processes: true, can_firewall: true,
        can_users_sys: true, can_cron: true, can_apt: true,
        can_ota: true, can_ssl: true, can_audit: true, can_file_manager: true
      }
    }
    return props.currentUser.permissions || {}
  })

  const canAccessTab = (tabId) => {
    if (!props.currentUser || props.currentUser.is_master_admin || props.currentUser.role === 'operator_utama') return true
    const isViewer = isViewerUser(props.currentUser)
    const p = userPerms.value
    const rules = {
      overview: true,
      problems: true,
      services: Boolean(p.can_services || isViewer),
      ports: Boolean(p.can_services || p.can_processes || p.can_firewall || isViewer),
      processes: Boolean(p.can_processes),
      firewall: Boolean(p.can_firewall),
      accounts: Boolean(p.can_users_sys || isViewer),
      cron: Boolean(p.can_cron || isViewer),
      packages: Boolean(p.can_apt || isViewer),
      ssl: Boolean(p.can_ssl || isViewer),
      logs: Boolean(p.can_audit || p.can_services),
      fim: Boolean(p.can_audit || isViewer),
      security_scan: Boolean(p.can_audit || isViewer),
      settings: Boolean(props.currentUser?.is_master_admin || p.can_manage_servers || p.can_server_control)
    }
    return rules[tabId] ?? true
  }

  const activeSSHSessions = computed(() => {
    const result = []
    for (const acc of accountsList.value) {
      const user = acc.user || acc.name
      for (const s of acc.sessions || []) {
        const from = (s.from || '').trim()
        if (from && !from.startsWith(':') && !from.toLowerCase().startsWith('local')) {
          result.push({ user, tty: s.tty || 'ssh', from, time: s.time })
        }
      }
    }
    return result
  })

  const subTabs = computed(() => {
    const allTabs = [
      { id: 'overview', label: t('tab_perf') },
      { id: 'problems', label: t('tab_incidents') },
      { id: 'services', label: t('ws_tab_services') },
      { id: 'ports', label: t('ws_tab_ports') },
      { id: 'processes', label: t('tab_tasks') },
      { id: 'firewall', label: t('tab_firewall') },
      { id: 'accounts', label: t('tab_users_ssh') },
      { id: 'cron', label: t('tab_cron') },
      { id: 'fim', label: t('tab_fim') },
      { id: 'packages', label: t('tab_packages') },
      { id: 'ssl', label: t('tab_ssl') },
      { id: 'security_scan', label: 'Security Scan' },
      { id: 'logs', label: t('tab_logs') },
      { id: 'settings', label: 'Settings' }
    ]
    return allTabs.filter(tab => canAccessTab(tab.id))
  })

  const allAssets = computed(() => props.assetsList || [])
  const filteredHosts = computed(() => {
    if (!hostSearchQuery.value) return allAssets.value
    const q = hostSearchQuery.value.toLowerCase()
    return allAssets.value.filter((h) => h.hostname.toLowerCase().includes(q) || (h.ip_address || '').includes(q))
  })

  let activeAbortController = null
  let tabAbortController = null
  let loadSeq = 0
  let loadedServerId = null
  const loadedTabs = new Set()

  const TAB_ENDPOINTS = {
    overview: ['/problems', '/services'],
    problems: ['/problems'],
    services: ['/services', '/problems'],
    ports: ['/ports', '/services'],
    processes: ['/processes'],
    firewall: ['/firewall'],
    accounts: ['/accounts'],
    cron: ['/cron'],
    fim: ['/fim'],
    packages: ['/packages'],
    ssl: ['/ssl'],
    security_scan: ['/security-scan'],
    logs: ['/logs'],
    settings: [],
  }

  async function fetchTabEndpoints(sid, endpoints, signal, seq) {
    if (!endpoints.length) return true
    const fetchJson = async (path) => {
      try {
        const res = await apiFetch(`/api/servers/${sid}${path}`, { signal })
        if (!res.ok) return { __error: res.status }
        return await res.json().catch(() => ({ __error: 'parse' }))
      } catch (err) {
        if (err?.name === 'AbortError') return { __aborted: true }
        return { __error: err?.message || 'network' }
      }
    }
    const isStale = () => seq !== loadSeq || signal?.aborted
    let allOk = true
    const handlers = {
      '/services': () => fetchJson('/services').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        servicesList.value = d.services || []
        monitoredServicesList.value = d.monitored_services || []
      }),
      '/processes': () => fetchJson('/processes').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        processesList.value = d.processes || []
      }),
      '/ports': () => fetchJson('/ports').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        portsList.value = d.ports || []
      }),
      '/accounts': () => fetchJson('/accounts').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        accountsList.value = d.accounts || []
        groupsList.value = d.groups || []
      }),
      '/problems': () => fetchJson('/problems').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        serverProblems.value = d.problems || []
      }),
      '/firewall': () => fetchJson('/firewall').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        firewallData.value = d.firewall || { status: 'unknown', rules: [] }
      }),
      '/cron': () => fetchJson('/cron').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        cronData.value = d.cron || { jobs: [] }
      }),
      '/packages': () => fetchJson('/packages').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        packagesList.value = d.packages || []
      }),
      '/ssl': () => fetchJson('/ssl').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        sslCertsList.value = d.certs || []
      }),
      '/logs': () => fetchJson('/logs').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        logsList.value = d.logs || []
        availableLogsList.value = d.available_logs || []
      }),
      '/fim': () => fetchJson('/fim').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        fimPathsList.value = d.paths || []
        fimEventsList.value = d.events || d.fim || []
      }),
      '/security-scan': () => fetchJson('/security-scan').then(d => {
        if (isStale() || d.__aborted) return
        if (d.__error) { allOk = false; return }
        securityScanData.value = {
          host_posture: d.host_posture || {},
          ignored_checks: d.ignored_checks || [],
          web_exposure: d.web_exposure || { webroots: [], port_exposures: [], sensitive_files: [] },
          webshell_scan: d.webshell_scan || { findings: [] },
          quarantined_files: d.quarantined_files || [],
          ignored_webshell_hashes: d.ignored_webshell_hashes || [],
        }
      }),
    }
    await Promise.allSettled(endpoints.filter(ep => handlers[ep]).map(ep => handlers[ep]()))
    return allOk
  }

  async function ensureTabLoaded(tabId) {
    const sid = currentServerId.value
    if (!sid || !props.isOpen) return
    if (loadedServerId === sid && loadedTabs.has(tabId)) return
    if (tabAbortController) tabAbortController.abort()
    tabAbortController = new AbortController()
    const { signal } = tabAbortController
    const seq = loadSeq
    const endpoints = TAB_ENDPOINTS[tabId] || []
    const ok = await fetchTabEndpoints(sid, endpoints, signal, seq)
    if (signal.aborted || seq !== loadSeq || currentServerId.value !== sid) return
    if (ok) loadedTabs.add(tabId)
    else toast.error(`Failed to load ${tabId} data for this host.`)
  }

  async function loadServerData(onAfterLoad, opts = {}) {
    const silent = Boolean(opts?.silent)
    if (!currentServerId.value) return
    if (silent && loading.value) return
    if (activeAbortController) activeAbortController.abort()
    activeAbortController = new AbortController()
    const { signal } = activeAbortController
    const seq = ++loadSeq
    const sid = currentServerId.value

    if (loadedServerId !== sid || !silent) {
      loadedTabs.clear()
      loadedServerId = sid
    }

    if (!silent) {
      loading.value = true
      if (server.value && server.value.id !== sid) {
        server.value = null
        servicesList.value = []
        monitoredServicesList.value = []
        serverProblems.value = []
        processesList.value = []
        portsList.value = []
        accountsList.value = []
        groupsList.value = []
        firewallData.value = { status: 'unknown', rules: [] }
        cronData.value = { jobs: [] }
        packagesList.value = []
        sslCertsList.value = []
        logsList.value = []
        availableLogsList.value = []
        fimPathsList.value = []
        fimEventsList.value = []
        securityScanData.value = { host_posture: {}, ignored_checks: [] }
      }
    }
    try {
      const res = await apiFetch(`/api/servers/${sid}`, { signal })
      const data = await res.json().catch(() => ({}))
      if (seq !== loadSeq || signal.aborted) return
      if (!res.ok || !data.ok) return
      server.value = data.server

      const currentTab = opts?.tab || activeSubTab?.value || 'overview'
      const endpoints = Array.from(new Set([...(TAB_ENDPOINTS[currentTab] || []), '/problems']))
      const ok = await fetchTabEndpoints(sid, endpoints, signal, seq)
      if (seq === loadSeq && !signal.aborted && ok) loadedTabs.add(currentTab)
      if (seq === loadSeq && onAfterLoad) onAfterLoad()
    } catch (err) {
      if (err?.name !== 'AbortError') console.error('Error fetching server workspace data:', err)
    } finally {
      if (seq === loadSeq) loading.value = false
    }
  }

  return {
    loading, server, servicesList, monitoredServicesList, processesList, portsList,
    accountsList, groupsList, serverProblems, firewallData, cronData, packagesList,
    sslCertsList, logsList, availableLogsList, fimPathsList, fimEventsList, securityScanData,
    userPerms, activeSSHSessions, subTabs, allAssets, filteredHosts, loadServerData, ensureTabLoaded
  }
}
