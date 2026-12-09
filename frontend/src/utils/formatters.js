export function formatBytes(bytes) {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
}

export function formatUptime(secs) {
  if (!secs || secs <= 0) return '-'
  const d = Math.floor(secs / 86400)
  const h = Math.floor((secs % 86400) / 3600)
  const m = Math.floor((secs % 3600) / 60)
  if (d > 0) return h > 0 ? `${d}d ${h}h` : `${d}d`
  if (h > 0) return `${h}h ${m}m`
  return `${m}m`
}

export function parseUtcDate(isoStr) {
  if (!isoStr) return new Date(NaN)
  if (isoStr instanceof Date) return isoStr
  const s = String(isoStr).trim()
  if (/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}/.test(s) && !/[Zz]|[+-]\d{2}:?\d{2}$/.test(s)) {
    return new Date(s.replace(' ', 'T') + 'Z')
  }
  return new Date(s)
}

export function formatIncidentTime(isoStr) {
  if (!isoStr) return '-'
  try {
    const d = parseUtcDate(isoStr)
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    const day = String(d.getDate()).padStart(2, '0')
    const mon = months[d.getMonth()]
    const h = String(d.getHours()).padStart(2, '0')
    const m = String(d.getMinutes()).padStart(2, '0')
    return `${day} ${mon} ${h}:${m}`
  } catch {
    return isoStr
  }
}

export function formatFullTime(isoStr) {
  if (!isoStr) return '-'
  try {
    return parseUtcDate(isoStr).toLocaleString('en-GB', { hour12: false })
  } catch {
    return String(isoStr)
  }
}

export function formatRelativeTime(isoStr) {
  if (!isoStr) return 'Never'
  try {
    const diffSec = Math.max(0, Math.floor((Date.now() - parseUtcDate(isoStr).getTime()) / 1000))
    if (diffSec < 60) return `${diffSec}s ago`
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
    return `${Math.floor(diffSec / 86400)}d ago`
  } catch {
    return String(isoStr)
  }
}

export function severityBadgeClass(sev) {
  const s = (sev || '').toLowerCase()
  if (s === 'danger') return 'bg-rose-950/90 text-rose-300 border-rose-600/80'
  if (s === 'critical' || s === 'average') return 'bg-orange-950/90 text-orange-300 border-orange-600/80'
  if (s === 'warning') return 'bg-amber-950/90 text-amber-300 border-amber-600/80'
  return 'bg-sky-950/90 text-sky-300 border-sky-600/80'
}

export function severityDotClass(sev) {
  const s = (sev || '').toLowerCase()
  if (s === 'danger') return 'bg-rose-500'
  if (s === 'critical' || s === 'average') return 'bg-orange-500'
  if (s === 'warning') return 'bg-amber-400'
  return 'bg-sky-400'
}

export function formatIncidentDuration(startedAt, _locale = null, resolvedAt = null) {
  if (!startedAt) return '-'
  try {
    const start = parseUtcDate(startedAt).getTime()
    const end = resolvedAt ? parseUtcDate(resolvedAt).getTime() : Date.now()
    const diff = Math.max(0, Math.floor((end - start) / 1000))
    if (diff < 60) return `${diff}s`
    const d = Math.floor(diff / 86400)
    const h = Math.floor((diff % 86400) / 3600)
    const m = Math.floor((diff % 3600) / 60)
    if (d > 0) return h > 0 ? `${d}d ${h}h` : `${d}d`
    if (h > 0) return `${h}h ${m}m`
    return `${m}m`
  } catch {
    return '-'
  }
}

export function getMeterLitSegments(val) {
  if (val === null || val === undefined || isNaN(val) || val <= 0) return 0
  if (val < 5) return 1
  return Math.min(10, Math.round(val / 10))
}

export function getMeterClass(val) {
  if (val >= 95) return 'on-red'
  if (val >= 90) return 'on-orange'
  if (val >= 85) return 'on-yellow'
  return 'on-green'
}

export function getMeterColor(val) {
  if (val >= 95) return '#ef4444'
  if (val >= 90) return '#f97316'
  if (val >= 85) return '#f59e0b'
  return '#10b981'
}

export function getUsageToneClass(val, warn = 60, crit = 80) {
  const num = Number(val || 0)
  if (num > crit) return 'text-rose-400 font-bold'
  if (num > warn) return 'text-amber-400 font-bold'
  return 'text-gray-200 font-medium'
}

export function getBarFillClass(val, base = 'cyber-bar-fill-cyan', warn = 60, crit = 80) {
  const num = Number(val || 0)
  if (num > crit) return 'cyber-bar-fill-crimson'
  if (num > warn) return 'cyber-bar-fill-amber'
  return base
}

export function isServerOnline(s) {
  if (!s) return false
  if (s.is_online !== undefined) return Boolean(s.is_online)
  if (s.last_seen) {
    const last = parseUtcDate(s.last_seen).getTime()
    return (Date.now() - last) <= 60000
  }
  return false
}

export function formatIncidentMessage(prob) {
  if (!prob) return ''
  const key = prob.key || ''
  const rawMsg = prob.message || ''

  if (key === 'apt_updates' || key === 'pkg_updates' || rawMsg.includes('menunggu upgrade') || rawMsg.includes('paket pembaruan')) {
    const countMatch = rawMsg.match(/(\d+)/)
    const count = countMatch ? countMatch[1] : ''
    return `${count} packages pending upgrade`.trim()
  }

  if (key.startsWith('service_down:')) {
    const svc = key.split(':')[1] || ''
    return `Service ${svc} Down`
  }

  if (key === 'agent_stale') {
    const ctx = parseIncidentContext(prob)
    const durMatch = rawMsg.match(/(\d+)\s*(mnt|min|m)/i)
    const dur = durMatch ? `${durMatch[1]}m` : '1m+'
    const reason = ctx.offline_reason || ''
    if (reason === 'operator_reboot' || reason === 'operator_poweroff') {
      return rawMsg || 'Host reboot or shutdown initiated by operator'
    }
    if (reason === 'agent_down' || rawMsg.includes('Host & SSH Reachable') || rawMsg.includes('Host Reachable')) {
      return `Agent Down (> ${dur})`
    }
    if (reason === 'ssh_unreachable' || rawMsg.includes('Ping OK, SSH Unreachable')) {
      return `SSH Unreachable (> ${dur})`
    }
    if (reason === 'network_or_host_down' || rawMsg.includes('Ping & SSH Failed') || rawMsg.toLowerCase().includes('offline')) {
      return `Server Offline (> ${dur})`
    }
    return rawMsg || `Server Offline (> ${dur})`
  }

  if (key.startsWith('ssh_active_session:')) {
    const target = key.replace('ssh_active_session:', '')
    return `Active SSH Session: ${target}`
  }

  if (key.includes('cpu')) {
    const pctMatch = rawMsg.match(/([\d.]+)%/)
    const pct = pctMatch ? `${pctMatch[1]}%` : ''
    return `High CPU usage: ${pct}`
  }

  if (key.includes('ram')) {
    const pctMatch = rawMsg.match(/([\d.]+)%/)
    const pct = pctMatch ? `${pctMatch[1]}%` : ''
    const isDanger = key === 'ram_danger' || rawMsg.toLowerCase().includes('kritis')
    return isDanger ? `Critical memory usage: ${pct}` : `High memory usage: ${pct}`
  }

  if (key === 'disk_ro_root') {
    return 'Root filesystem (/) mounted read-only'
  }

  if (key.startsWith('disk_danger:') || key.startsWith('disk_warning:')) {
    const mount = key.split(':')[1] || '/'
    const pctMatch = rawMsg.match(/([\d.]+)%/)
    const pct = pctMatch ? `${pctMatch[1]}%` : ''
    const isDanger = key.startsWith('disk_danger:')
    return isDanger ? `Disk nearly full on ${mount}: ${pct}` : `High disk usage on ${mount}: ${pct}`
  }

  if (key.startsWith('fim_anomaly:')) {
    const path = key.slice('fim_anomaly:'.length) || '/'
    return `File integrity change: ${path}`
  }

  if (key.startsWith('probe_failed:')) {
    return rawMsg
      .replace(/\bGAGAL:/g, 'Failed:')
      .replace(/Timeout membaca respons/gi, 'Response read timeout')
      .replace(/Gagal terhubung/gi, 'Connection failed')
      .replace(/Koneksi ditolak/gi, 'Connection refused')
      .replace(/Gagal resolve DNS/gi, 'DNS resolution failed')
  }

  return rawMsg
}

export function parseIncidentContext(prob) {
  const raw = prob?.context
  if (!raw) return {}
  if (typeof raw === 'object') return raw
  try {
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

export function formatIncidentRootCause(prob) {
  const k = prob?.key || ''
  const ctx = parseIncidentContext(prob)
  if (k === 'agent_stale') {
    if (ctx.probable_cause) return ctx.probable_cause
    const msg = String(prob?.message || '')
    if (msg.includes('Host & SSH Reachable') || msg.includes('Host Reachable')) {
      return 'Host OS and SSH are reachable, but pantau-agent stopped reporting.'
    }
    if (msg.includes('Ping OK, SSH Unreachable')) {
      return 'Host replies to ping, but SSH is closed or blocked by firewall.'
    }
    if (msg.includes('rebooting') || msg.includes('powered off')) {
      return msg
    }
    return 'Host unreachable via ping and SSH for over 60s.'
  }
  if (k.startsWith('ssh_active_session:')) return 'Active remote SSH session on host.'
  if (k.startsWith('service_down:')) return `Service ${k.split(':')[1] || 'unit'} is stopped or failed.`
  if (k === 'failed_logins') return 'Repeated failed SSH logins from external IP(s).'
  if (k.includes('pkg_updates') || k.includes('apt_updates')) return 'Pending OS or security package updates available.'
  if (k === 'agent_outdated') return 'pantau-agent is running an older version than Pantau Server.'
  if (k.startsWith('fim_anomaly:')) return 'Monitored file differs from its integrity baseline.'
  if (k.startsWith('oom_kill:')) return 'Kernel OOM killer terminated a process due to memory exhaustion.'
  if (k.startsWith('disk_io_error')) return 'Kernel reported block device I/O errors.'
  if (k.startsWith('disk_ro:')) return `Filesystem (${k.slice('disk_ro:'.length) || '/'}) remounted read-only after I/O errors.`
  if (k.includes('kernel_panic')) return 'Kernel panic or fatal hardware/driver error.'
  if (k.startsWith('ssl_')) return 'TLS/SSL certificate is expired or nearing expiration.'
  if (k.startsWith('probe_failed:')) return 'HTTP/TCP endpoint check failed or timed out.'
  if (k.includes('cpu')) return 'CPU usage exceeded the alert threshold.'
  if (k.includes('ram') || k.includes('swap')) return 'RAM or swap usage exceeded the alert threshold.'
  if (k.includes('disk') || k.includes('mount_')) return 'Disk usage exceeded the alert threshold.'
  return 'Host metric exceeded the alert threshold.'
}

export function formatIncidentTip(prob) {
  if (!prob) return ''
  const key = prob.key || ''
  const rawTip = prob.tip || ''
  const ctx = parseIncidentContext(prob)

  if (key === 'agent_stale') {
    return ctx.remediation || rawTip || 'Check pantau-agent service status and host network connectivity.'
  }

  if (key === 'apt_updates' || key === 'pkg_updates') {
    return 'Open Host Workspace and run Update OS or Upgrade OS. Manual: sudo apt update && sudo apt upgrade'
  }

  if (key.startsWith('service_down:')) {
    const svc = key.split(':')[1] || 'service'
    return `Check status: sudo systemctl status ${svc} | Restart: sudo systemctl restart ${svc} | Logs: journalctl -u ${svc} -n 50`
  }

  if (key.startsWith('ssh_active_session:')) {
    return 'Verify the source IP and user. Terminate the session if unauthorized.'
  }

  if (key.includes('cpu')) {
    return rawTip || 'Inspect top CPU-consuming processes in Host Workspace or run: sudo ps aux --sort=-%cpu | head -10'
  }

  if (key.includes('ram') || key.includes('swap')) {
    return rawTip || 'Inspect top memory consumers in Host Workspace or run: sudo ps aux --sort=-%mem | head -10'
  }

  if (key === 'disk_ro_root' || key.startsWith('disk_ro:')) {
    return rawTip || 'Kernel mounted the filesystem read-only to prevent corruption. Check dmesg and run fsck.'
  }

  if (key.startsWith('disk_danger:') || key.startsWith('disk_warning:')) {
    const mount = key.split(':')[1] || '/'
    return `${mount} is running low on space. Clean up old logs or expand the disk.`
  }

  if (key.startsWith('fim_anomaly:')) {
    const path = key.slice('fim_anomaly:'.length) || '/'
    return `${path} was modified. Review the change in the Integrity (FIM) tab and update the baseline if expected.`
  }

  if (key.startsWith('probe_failed:')) {
    return 'Check endpoint availability, network routing, and target service status.'
  }

  return rawTip
}

/**
 * Determine whether a user object holds read-only viewer privileges.
 */
export function isViewerUser(user) {
  if (!user) return true
  const role = String(user.role || '').toLowerCase()
  return user.is_guest === true || ['viewer', 'guest', 'tamu'].includes(role)
}

export function autoFixBadgeClass(st) {
  if (st === 'queued' || st === 'executing') return 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40'
  if (st === 'suggested') return 'bg-sky-500/20 text-sky-300 border-sky-500/40'
  if (st === 'tripped' || st === 'blocked') return 'bg-amber-500/20 text-amber-300 border-amber-500/40'
  return 'bg-gray-700/40 text-gray-300 border-gray-600'
}

export function formatIncidentImpact(prob) {
  const ctx = parseIncidentContext(prob)
  if (ctx.impact) return ctx.impact
  const k = prob?.key || ''
  if (k === 'agent_stale') return 'Monitoring and remote actions are unavailable until the host or pantau-agent recovers.'
  if (k.startsWith('ssh_active_session:')) return 'Potential unauthorized access if the source IP is unknown.'
  if (k === 'failed_logins') return 'Ongoing brute-force attempts risk unauthorized SSH access.'
  if (k.startsWith('service_down:')) return 'Dependent services or ports may be unavailable.'
  if (k.startsWith('oom_kill:')) return 'Processes were killed abruptly, likely causing service disruption.'
  if (k.startsWith('disk_ro:') || k.startsWith('disk_io_error')) return 'Disk writes will fail; apps and databases may crash or lose data.'
  if (k.includes('disk')) return 'A full disk will cause write failures, database stalls, and app crashes.'
  if (k.includes('ram') || k.includes('swap')) return 'Low memory can cause heavy swapping, high latency, or OOM kills.'
  if (k.includes('cpu')) return 'High CPU slows down request handling and background jobs.'
  if (k.startsWith('fim_anomaly:')) return 'Unexpected file changes may indicate tampering or unapproved edits.'
  if (k.startsWith('ssl_')) return 'Expired TLS/SSL certificates will break HTTPS and API connections.'
  if (k.startsWith('probe_failed:')) return 'Users or dependent services cannot reach this endpoint.'
  if (k === 'apt_updates' || k === 'pkg_updates') return 'Unpatched packages leave known vulnerabilities open.'
  if (k === 'agent_outdated') return 'Older agent versions may miss new metrics or bug fixes.'
  return 'May degrade performance or stability if left unresolved.'
}

export function formatIncidentRecommendation(prob) {
  const ctx = parseIncidentContext(prob)
  if (ctx.remediation) return ctx.remediation
  const k = prob?.key || ''
  if (k.startsWith('ssh_active_session:')) return 'Verify the source IP and user; terminate the session if unauthorized.'
  if (k.startsWith('service_down:')) return `Restart unit via: sudo systemctl restart ${k.split(':')[1] || 'service'}`
  if (k === 'failed_logins') return 'Review source IPs and block repeat offenders in the Firewall tab.'
  if (k.startsWith('oom_kill:')) return 'Check memory usage trends and add RAM or cap memory-heavy services.'
  return 'Check the Host Workspace tabs to diagnose and fix the issue.'
}

export function formatIncidentCli(prob) {
  const ctx = parseIncidentContext(prob)
  const k = prob?.key || ''
  if (k === 'agent_stale' && ctx.offline_reason === 'agent_down') return 'sudo systemctl status pantau-agent && sudo journalctl -u pantau-agent -n 30'
  if (k.startsWith('ssh_active_session:')) {
    const tty = (k.split(':')[2] || 'pts/0').replace(/_/g, '/')
    return `sudo pkill -9 -t ${tty}`
  }
  if (k.startsWith('service_down:')) {
    const sName = k.split(':')[1] || 'service'
    return `sudo systemctl restart ${sName} && sudo systemctl status ${sName}`
  }
  if (k === 'failed_logins') return 'sudo tail -n 50 /var/log/auth.log'
  if (k.startsWith('oom_kill:')) return 'sudo dmesg -T | grep -i -E "oom|killed process" | tail -20'
  if (k.includes('disk')) return 'sudo journalctl --vacuum-size=200M && sudo du -xh --max-depth=2 / | sort -rh | head -15'
  if (k.includes('ram') || k.includes('swap')) return 'sudo ps aux --sort=-%mem | head -10'
  if (k.includes('cpu')) return 'sudo ps aux --sort=-%cpu | head -10'
  return ''
}
