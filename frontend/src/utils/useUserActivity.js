import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { apiFetch } from './api'

/**
 * Manages user activity modal fetching, category chips, filtering, pagination, and CSV export.
 */
export function useUserActivity(props) {
  const loading = ref(false)
  const errorMsg = ref('')
  const rows = ref([])
  const search = ref('')
  const typeFilter = ref('')
  const currentPage = ref(1)
  const pageSize = ref(25)

  watch([search, typeFilter], () => { currentPage.value = 1 })

  const categoryChips = computed(() => {
    const counts = { aktif: 0, login: 0, selesai: 0, shell: 0, sudo: 0, proses: 0, cron: 0, sistem: 0, gagal: 0, sudo_gagal: 0 }
    for (const r of rows.value) {
      const tp = r.type === 'sukses' ? 'login' : r.type
      if (tp in counts) counts[tp]++
    }
    const defs = [
      { id: 'aktif', label: 'Active', cls: 'bg-emerald-950 text-emerald-300 border-emerald-700' },
      { id: 'login', label: 'Login', cls: 'bg-cyan-950 text-cyan-300 border-cyan-700' },
      { id: 'selesai', label: 'Completed', cls: 'bg-gray-800 text-gray-300 border-gray-700' },
      { id: 'shell', label: 'Shell', cls: 'bg-sky-950 text-sky-300 border-sky-700' },
      { id: 'sudo', label: 'Sudo', cls: 'bg-amber-950 text-amber-300 border-amber-700' },
      { id: 'proses', label: 'Processes', cls: 'bg-indigo-950 text-indigo-300 border-indigo-700' },
      { id: 'cron', label: 'Cron', cls: 'bg-purple-950 text-purple-300 border-purple-700' },
      { id: 'sistem', label: 'System', cls: 'bg-blue-950 text-blue-300 border-blue-700' },
      { id: 'gagal', label: 'Failed Login', cls: 'bg-rose-950 text-rose-300 border-rose-700' },
      { id: 'sudo_gagal', label: 'Failed Sudo', cls: 'bg-rose-950 text-rose-300 border-rose-700' },
    ]
    return defs.map(d => ({ ...d, count: counts[d.id] })).filter(d => d.count > 0)
  })

  const filteredRows = computed(() => {
    const q = search.value.trim().toLowerCase()
    return rows.value.filter((r) => {
      const tp = r.type === 'sukses' ? 'login' : r.type
      if (typeFilter.value && tp !== typeFilter.value) return false
      if (!q) return true
      return `${r.ts || r.time || ''} ${r.type || ''} ${r.tty || ''} ${r.from || r.ip || ''} ${r.pwd || ''} ${r.command || r.cmd || r.method || r.detail || ''}`.toLowerCase().includes(q)
    })
  })

  const paginatedRows = computed(() => {
    if (pageSize.value === 'all') return filteredRows.value
    const lim = parseInt(pageSize.value, 10) || 25
    return filteredRows.value.slice((currentPage.value - 1) * lim, currentPage.value * lim)
  })

  function formatTypeLabel(tp) {
    const map = {
      aktif: 'ACTIVE', login: 'LOGIN', sukses: 'LOGIN', selesai: 'LOGOUT',
      shell: 'SHELL', sudo: 'SUDO', proses: 'PROCESS', cron: 'CRON',
      sistem: 'SYSTEM', gagal: 'FAILED LOGIN', sudo_gagal: 'FAILED SUDO',
    }
    return map[tp] || String(tp || '-').toUpperCase()
  }

  function typeBadgeClass(tp) {
    if (tp === 'aktif') return 'bg-emerald-950 text-emerald-300 border-emerald-700'
    if (tp === 'login' || tp === 'sukses' || tp === 'shell') return 'bg-cyan-950 text-cyan-300 border-cyan-700'
    if (tp === 'sudo' || tp === 'polkit') return 'bg-amber-950 text-amber-300 border-amber-700'
    if (tp === 'gagal' || tp === 'sudo_gagal') return 'bg-rose-950 text-rose-300 border-rose-700'
    if (tp === 'cron') return 'bg-purple-950 text-purple-300 border-purple-700'
    return 'bg-gray-800 text-gray-300 border-gray-700'
  }

  let fetchGen = 0

  async function fetchActivity() {
    if (!props.serverId || !props.username) return
    const myGen = ++fetchGen
    loading.value = true
    errorMsg.value = ''
    rows.value = []
    try {
      const res = await apiFetch('/api/logs/request', {
        method: 'POST',
        body: JSON.stringify({ server_id: props.serverId, unit: 'USER_ACTIVITY', lines: 200, detail: props.username }),
      })
      const created = await res.json()
      if (myGen !== fetchGen) return
      if (!res.ok) throw new Error(created.detail || 'Failed to request user activity')
      const rid = created.request_id || created.id

      for (let i = 0; i < 20; i++) {
        await new Promise((r) => setTimeout(r, 700))
        if (myGen !== fetchGen) return
        const poll = await apiFetch(`/api/logs/request/${rid}`)
        const pdata = await poll.json()
        if (myGen !== fetchGen) return
        if (pdata.status === 'success') {
          const parsed = typeof pdata.result === 'string' ? JSON.parse(pdata.result || '{}') : (pdata.result || {})
          rows.value = Array.isArray(parsed) ? parsed : (parsed.logins || parsed.events || parsed.entries || parsed.logs || [])
          return
        }
        if (pdata.status === 'failed') throw new Error(pdata.result || 'Agent failed to collect user activity')
      }
      throw new Error('Timed out waiting for agent user activity response')
    } catch (e) {
      if (myGen === fetchGen) errorMsg.value = e.message || 'Failed to load user activity'
    } finally {
      if (myGen === fetchGen) loading.value = false
    }
  }

  function exportCsv() {
    const esc = (v) => {
      let s = String(v ?? '')
      if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`
      return `"${s.replace(/"/g, '""')}"`
    }
    const lines = ['Time,Type,TTY,Source IP,PWD,Command']
    for (const r of filteredRows.value) {
      lines.push([r.ts || r.time || r.timestamp, formatTypeLabel(r.type), r.tty || r.terminal, r.from || r.ip || r.source, r.pwd, r.command || r.cmd || r.method || r.detail].map(esc).join(','))
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `user-activity-${props.username}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  watch(() => props.isOpen, (open) => {
    if (open) { typeFilter.value = ''; search.value = ''; fetchActivity() }
    else { fetchGen++; loading.value = false }
  })

  onBeforeUnmount(() => { fetchGen++ })

  return {
    loading, errorMsg, rows, search, typeFilter, currentPage, pageSize,
    categoryChips, filteredRows, paginatedRows,
    formatTypeLabel, typeBadgeClass, fetchActivity, exportCsv,
  }
}
