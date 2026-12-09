import { describe, it, expect, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useControlPlaneStore } from '../stores/controlPlane'
import { extractErrorMessage, getAuthHeaders } from '../utils/api'
import { useToast } from '../utils/useToast'
import { formatIncidentMessage, formatIncidentRootCause, formatIncidentTip, formatRelativeTime, parseUtcDate } from '../utils/formatters'

describe('Control Plane Store & Core Utils', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    document.cookie = 'pantau_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  })

  it('extractErrorMessage parses FastAPI detail arrays and strings', () => {
    expect(extractErrorMessage({ detail: 'Invalid credentials' })).toBe('Invalid credentials')
    expect(extractErrorMessage({ detail: [{ msg: 'Field required' }, 'Bad input'] })).toBe('Field required; Bad input')
    expect(extractErrorMessage(null, 'Fallback')).toBe('Fallback')
  })

  it('getAuthHeaders injects X-CSRF-Token only when cookie is present', () => {
    expect(getAuthHeaders()).toEqual({})
    document.cookie = 'pantau_csrf=csrf123; path=/'
    expect(getAuthHeaders({ 'X-Test': '1' })).toEqual({ 'X-CSRF-Token': 'csrf123', 'X-Test': '1' })
  })

  it('useToast pushes and dismisses notifications cleanly', () => {
    const toast = useToast()
    const id = toast.success('Saved host', 0)
    expect(toast.toasts.value.some((t) => t.id === id && t.type === 'success')).toBe(true)
    toast.dismiss(id)
    expect(toast.toasts.value.some((t) => t.id === id)).toBe(false)
  })

  it('useControlPlaneStore enforces RBAC tab permissions and problem counts', () => {
    const store = useControlPlaneStore()
    store.currentUser = { id: 2, username: 'op1', is_master_admin: false, permissions: { can_audit: false } }
    expect(store.canAccessTab('dashboard')).toBe(true)
    expect(store.canAccessTab('incidents')).toBe(true)
    expect(store.canAccessTab('audit')).toBe(false)
    expect(store.canAccessTab('settings')).toBe(false)

    store.currentUser = { id: 1, username: 'root', is_master_admin: true }
    expect(store.canAccessTab('audit')).toBe(true)
    expect(store.canAccessTab('settings')).toBe(true)

    store.problems = [
      { id: 1, key: 'ssh_active_session:root', severity: 'info', message: 'SSH', is_active: true, is_ignored: false },
      { id: 2, key: 'agent_stale', severity: 'danger', message: 'Host down', is_active: true, is_ignored: false },
      { id: 3, key: 'disk_high', severity: 'warning', message: 'Ignored', is_active: true, is_ignored: true },
    ]
    expect(store.activeProblemsCount).toBe(2)
    expect(store.activeSSHCount).toBe(1)
    expect(store.activeDangerIncidents).toHaveLength(1)
  })

  it('parseUtcDate normalizes naive ISO timestamps as UTC', () => {
    const naive = parseUtcDate('2026-12-02T15:00:00')
    const explicit = parseUtcDate('2026-12-02T15:00:00Z')
    expect(naive.getTime()).toBe(explicit.getTime())
    const recentIso = new Date(Date.now() - 10_000).toISOString().replace('Z', '')
    expect(formatRelativeTime(recentIso)).toMatch(/^\d+s ago$/)
  })

  it('formatIncidentRootCause and formatIncidentTip preserve specific offline diagnosis', () => {
    const prob = {
      key: 'agent_stale',
      message: 'Agent down (> 2m): Host & SSH Reachable',
      tip: 'OS and SSH port are responding, but pantau-agent stopped reporting.',
      context: JSON.stringify({
        offline_reason: 'agent_down',
        probable_cause: 'Server OS and SSH port are online, but pantau-agent stopped reporting.',
        remediation: 'Check daemon: sudo systemctl status pantau-agent',
      }),
    }
    expect(formatIncidentRootCause(prob)).toContain('pantau-agent stopped reporting')
    expect(formatIncidentTip(prob)).toBe('Check daemon: sudo systemctl status pantau-agent')
    expect(formatIncidentMessage(prob)).toBe('Agent down (> 2m, ping & SSH OK)')
    expect(formatIncidentMessage({
      key: 'agent_stale',
      message: 'Server Offline (> 14m): Ping & SSH Failed',
      context: JSON.stringify({ offline_reason: 'network_or_host_down' }),
    })).toBe('Host unreachable: ping & SSH failed (> 14m)')
    expect(formatIncidentMessage({
      key: 'disk_usage:/',
      severity: 'danger',
      message: 'Disk nearly full on /: 92.3%',
      context: JSON.stringify({ mount: '/', pct: 92.3, total: 983.7 * 1024 ** 3, threshold: 90 }),
    })).toBe('FS [/]: Space critically low (92.3% > 90%, total 983.7 GB)')
    expect(formatIncidentMessage({
      key: 'ram_usage',
      severity: 'warning',
      message: 'High memory usage (warning): 91.2%',
      context: JSON.stringify({ ram_pct: 91.2, used: 14.6 * 1024 ** 3, total: 16 * 1024 ** 3, threshold: 85 }),
    })).toBe('High RAM usage: 91.2% (14.6 GB / 16.0 GB, > 85%)')
    expect(formatIncidentMessage({
      key: 'disk_io_latency:/',
      severity: 'warning',
      message: 'Disk /: High I/O latency (34.2 ms > 20 ms)',
      context: JSON.stringify({ mount: '/', await_ms: 34.2, threshold: 20 }),
    })).toBe('Disk /: High I/O latency (34.2 ms > 20 ms)')
    expect(formatIncidentMessage({
      key: 'service_flapping:nginx',
      severity: 'critical',
      message: 'Service nginx: Frequent restarts (4x in 10m)',
      context: JSON.stringify({ service: 'nginx', restarts: 4, window_min: 10 }),
    })).toBe('Service nginx: Frequent restarts (4x in 10m)')

    for (const sample of [
      { key: 'service_down:nginx', message: 'Service nginx is down' },
      { key: 'service_flapping:nginx', message: 'Service nginx: Frequent restarts (4x in 10m)' },
      { key: 'disk_io_latency:/', message: 'Disk /: High I/O latency (34.2 ms > 20 ms)' },
      { key: 'disk_usage:/', message: 'Disk nearly full on /: 92.3%' },
      { key: 'ram_usage', message: 'High memory usage: 91.2%' },
      { key: 'cpu_usage', message: 'High CPU usage: 96.4%' },
      { key: 'oom_kill:mysqld', message: 'OOM killed mysqld' },
      { key: 'fim_anomaly:/etc/passwd', message: 'Changed /etc/passwd' },
    ]) {
      expect(() => formatIncidentTip(sample)).not.toThrow()
      expect(() => formatIncidentRootCause(sample)).not.toThrow()
      expect(() => formatIncidentMessage(sample)).not.toThrow()
    }
  })
})
