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
      return rawMsg || 'Host reboot/poweroff initiated by operator'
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
    return `High CPU utilization: ${pct}`
  }

  if (key.includes('ram')) {
    const pctMatch = rawMsg.match(/([\d.]+)%/)
    const pct = pctMatch ? `${pctMatch[1]}%` : ''
    const isDanger = key === 'ram_danger' || rawMsg.toLowerCase().includes('kritis')
    return isDanger ? `Critical RAM allocation: ${pct}` : `High RAM allocation: ${pct}`
  }

  if (key === 'disk_ro_root') {
    return 'Root filesystem (/) switched to Read-Only mode'
  }

  if (key.startsWith('disk_danger:') || key.startsWith('disk_warning:')) {
    const mount = key.split(':')[1] || '/'
    const pctMatch = rawMsg.match(/([\d.]+)%/)
    const pct = pctMatch ? `${pctMatch[1]}%` : ''
    const isDanger = key.startsWith('disk_danger:')
    return isDanger ? `Storage almost exhausted on ${mount}: ${pct}` : `High storage capacity on ${mount}: ${pct}`
  }

  if (key.startsWith('fim_anomaly:')) {
    const path = key.slice('fim_anomaly:'.length) || '/'
    return `File Integrity Changed: ${path}`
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
      return 'Server OS and SSH port are online, but pantau-agent stopped reporting telemetry.'
    }
    if (msg.includes('Ping OK, SSH Unreachable')) {
      return 'Host responds to ICMP Ping, but TCP/SSH port is closed or blocked by firewall.'
    }
    if (msg.includes('rebooting') || msg.includes('powered off')) {
      return msg
    }
    return 'Host failed Ping and SSH reachability checks for more than 60 seconds.'
  }
  if (k.startsWith('ssh_active_session:')) return 'Active remote interactive SSH login session detected on host.'
  if (k.startsWith('service_down:')) return `System service unit (${k.split(':')[1] || 'service'}) is inactive or failed.`
  if (k === 'failed_logins') return 'Repeated SSH authentication failures detected from external IP(s).'
  if (k.includes('pkg_updates') || k.includes('apt_updates')) return 'Linux package repository indicates pending OS or security updates.'
  if (k === 'agent_outdated') return 'Remote pantau-agent version is behind the control-plane version.'
  if (k.startsWith('fim_anomaly:')) return 'File integrity baseline mismatch detected on monitored system path.'
  if (k.startsWith('oom_kill:')) return 'Linux kernel Out-Of-Memory killer terminated a process due to memory exhaustion.'
  if (k.startsWith('disk_io_error')) return 'Kernel reported physical or virtual block device I/O errors.'
  if (k.startsWith('disk_ro:')) return `Kernel remounted filesystem (${k.slice('disk_ro:'.length) || '/'}) as read-only after I/O errors.`
  if (k.includes('kernel_panic')) return 'Critical kernel panic or fatal hardware/driver fault detected.'
  if (k.startsWith('ssl_')) return 'TLS/SSL certificate is expired or nearing expiration.'
  if (k.startsWith('probe_failed:')) return 'Synthetic HTTP/TCP endpoint check failed or timed out from control plane.'
  if (k.includes('cpu')) return 'CPU computing load exceeded designated operational threshold limit.'
  if (k.includes('ram') || k.includes('swap')) return 'Physical RAM or swap memory usage exceeded safe operational threshold.'
  if (k.includes('disk') || k.includes('mount_')) return 'Filesystem storage volume utilization exceeded safe operating quota.'
  return 'Telemetry anomaly detected by Pantau Server evaluation engine.'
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
    return 'Verify the source IP and operator. If unauthorized, terminate the SSH session immediately.'
  }

  if (key.includes('cpu')) {
    return rawTip || 'Inspect top CPU-consuming processes in Host Workspace or run: sudo ps aux --sort=-%cpu | head -10'
  }

  if (key.includes('ram') || key.includes('swap')) {
    return rawTip || 'Inspect top memory consumers in Host Workspace or run: sudo ps aux --sort=-%mem | head -10'
  }

  if (key === 'disk_ro_root' || key.startsWith('disk_ro:')) {
    return rawTip || 'System integrity risk! Kernel locked storage to read-only to prevent corruption. Inspect dmesg and run fsck.'
  }

  if (key.startsWith('disk_danger:') || key.startsWith('disk_warning:')) {
    const mount = key.split(':')[1] || '/'
    return `Partition ${mount} storage capacity threshold reached. Perform log cleanup or disk expansion.`
  }

  if (key.startsWith('fim_anomaly:')) {
    const path = key.slice('fim_anomaly:'.length) || '/'
    return `File or directory ${path} recorded a file integrity change. Open the Integrity (FIM) tab to review history or update baseline if authorized.`
  }

  if (key.startsWith('probe_failed:')) {
    return 'Verify target endpoint availability, network reachability, and service health.'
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
  if (k === 'agent_stale') return 'Host telemetry and remote controls are unavailable until connectivity or pantau-agent recovers.'
  if (k.startsWith('ssh_active_session:')) return 'Risk of unauthorized access if origin IP is unrecognized.'
  if (k === 'failed_logins') return 'Brute-force login attempts may compromise host access if weak credentials exist.'
  if (k.startsWith('service_down:')) return 'Associated services or socket ports are unavailable to clients.'
  if (k.startsWith('oom_kill:')) return 'Critical application processes may have been killed abruptly, causing service interruption.'
  if (k.startsWith('disk_ro:') || k.startsWith('disk_io_error')) return 'Storage write operations fail and applications or databases may corrupt or crash.'
  if (k.includes('disk')) return 'Full storage volumes lead to write failures, database stalls, and crash events.'
  if (k.includes('ram') || k.includes('swap')) return 'Memory exhaustion risks heavy swap thrashing, severe latency, or kernel OOM kills.'
  if (k.includes('cpu')) return 'Sustained CPU saturation slows down request handling and background jobs.'
  if (k.startsWith('fim_anomaly:')) return 'Unexpected file changes in system paths may indicate unauthorized tampering or unreviewed edits.'
  if (k.startsWith('ssl_')) return 'Expired TLS/SSL certificates cause browser and API client connection failures.'
  if (k.startsWith('probe_failed:')) return 'External users or dependent systems cannot reach the monitored endpoint.'
  if (k === 'apt_updates' || k === 'pkg_updates') return 'Unpatched OS packages leave known security vulnerabilities exposed.'
  if (k === 'agent_outdated') return 'Outdated agent may lack latest telemetry collectors or security fixes.'
  return 'May cause performance degradation and infrastructure instability if unmitigated.'
}

export function formatIncidentRecommendation(prob) {
  const ctx = parseIncidentContext(prob)
  if (ctx.remediation) return ctx.remediation
  const k = prob?.key || ''
  if (k.startsWith('ssh_active_session:')) return 'Verify origin IP and user. If unapproved, terminate active session immediately.'
  if (k.startsWith('service_down:')) return `Restart unit via: sudo systemctl restart ${k.split(':')[1] || 'service'}`
  if (k === 'failed_logins') return 'Review attacking IPs and block persistent offenders via Host Firewall.'
  if (k.startsWith('oom_kill:')) return 'Inspect memory usage trends and increase RAM or limit memory-hungry services.'
  return 'Inspect Host Workspace tabs to locate and resolve the underlying cause.'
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
