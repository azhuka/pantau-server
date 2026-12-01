import { ref, computed } from 'vue'

export function useWorkspaceState({ props, currentServerId, hostSearchQuery, t }) {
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
    const isViewer = props.currentUser?.role === 'viewer'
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
      logs: Boolean(p.can_audit || p.can_services || isViewer),
      fim: Boolean(p.can_audit || isViewer)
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
      { id: 'logs', label: t('tab_logs') }
    ]
    return allTabs.filter(tab => canAccessTab(tab.id))
  })

  const allAssets = computed(() => (props.assetsList?.length ? props.assetsList : props.fleetServers))
  const filteredHosts = computed(() => {
    if (!hostSearchQuery.value) return allAssets.value
    const q = hostSearchQuery.value.toLowerCase()
    return allAssets.value.filter((h) => h.hostname.toLowerCase().includes(q) || (h.ip_address || '').includes(q))
  })

  async function loadServerData(onAfterLoad) {
    if (!currentServerId.value) return
    loading.value = true
    const headers = { Authorization: `Bearer ${localStorage.getItem('pantau_token')}` }
    try {
      const res = await fetch(`/api/servers/${currentServerId.value}`, { headers })
      const data = await res.json()
      if (data.ok) server.value = data.server
      const sid = currentServerId.value
      const fetchJson = (path) => fetch(`/api/servers/${sid}${path}`, { headers }).then(r => r.json()).catch(() => ({}))
      await Promise.allSettled([
        fetchJson('/services').then(d => { servicesList.value = d.services || []; monitoredServicesList.value = d.monitored_services || [] }),
        fetchJson('/processes').then(d => { processesList.value = d.processes || [] }),
        fetchJson('/ports').then(d => { portsList.value = d.ports || [] }),
        fetchJson('/accounts').then(d => { accountsList.value = d.accounts || []; groupsList.value = d.groups || [] }),
        fetchJson('/problems').then(d => { serverProblems.value = d.problems || [] }),
        fetchJson('/firewall').then(d => { firewallData.value = d.firewall || { status: 'unknown', rules: [] } }),
        fetchJson('/cron').then(d => { cronData.value = d.cron || { jobs: [] } }),
        fetchJson('/packages').then(d => { packagesList.value = d.packages || [] }),
        fetchJson('/ssl').then(d => { sslCertsList.value = d.certs || [] }),
        fetchJson('/logs').then(d => { logsList.value = d.logs || []; availableLogsList.value = d.available_logs || [] }),
        fetchJson('/fim').then(d => { fimPathsList.value = d.paths || []; fimEventsList.value = d.events || d.fim || [] }),
      ])
      if (onAfterLoad) onAfterLoad()
    } catch (err) {
      console.error('Error fetching server workspace data:', err)
    } finally {
      loading.value = false
    }
  }

  return {
    loading, server, servicesList, monitoredServicesList, processesList, portsList,
    accountsList, groupsList, serverProblems, firewallData, cronData, packagesList,
    sslCertsList, logsList, availableLogsList, fimPathsList, fimEventsList,
    userPerms, activeSSHSessions, subTabs, allAssets, filteredHosts, loadServerData
  }
}
