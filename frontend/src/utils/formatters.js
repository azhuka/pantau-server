export function formatBytes(bytes) {
  const n = Number(bytes)
  if (!Number.isFinite(n) || n <= 0) return '0 B'
  if (n < 1) return `${n} B`
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
  const i = Math.min(sizes.length - 1, Math.floor(Math.log(n) / Math.log(k)))
  return parseFloat((n / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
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
    if (Number.isNaN(d.getTime())) return '-'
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
    const d = parseUtcDate(isoStr)
    if (Number.isNaN(d.getTime())) return '-'
    return d.toLocaleString('en-GB', { hour12: false })
  } catch {
    return String(isoStr)
  }
}

export function formatRelativeTime(isoStr) {
  if (!isoStr) return 'Never'
  try {
    const ts = parseUtcDate(isoStr).getTime()
    if (Number.isNaN(ts)) return '-'
    const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000))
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
  if (s === 'high' || s === 'danger') return 'bg-rose-950/90 text-rose-300 border-rose-600/80'
  if (s === 'average' || s === 'critical') return 'bg-orange-950/90 text-orange-300 border-orange-600/80'
  if (s === 'warning') return 'bg-amber-950/90 text-amber-300 border-amber-600/80'
  return 'bg-sky-950/90 text-sky-300 border-sky-600/80'
}

export function severityDotClass(sev) {
  const s = (sev || '').toLowerCase()
  if (s === 'high' || s === 'danger') return 'bg-rose-500'
  if (s === 'average' || s === 'critical') return 'bg-orange-500'
  if (s === 'warning') return 'bg-amber-400'
  return 'bg-sky-400'
}

export function formatIncidentDuration(startedAt, _locale = null, resolvedAt = null) {
  if (!startedAt) return '-'
  try {
    const start = parseUtcDate(startedAt).getTime()
    const end = resolvedAt ? parseUtcDate(resolvedAt).getTime() : Date.now()
    if (Number.isNaN(start) || Number.isNaN(end)) return '-'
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

export function getMeterClass(val, warn = 85, critical = 90, danger = 95) {
  const num = Number(val || 0)
  if (num >= danger) return 'on-red'
  if (num >= critical) return 'on-orange'
  if (num >= warn) return 'on-yellow'
  return 'on-green'
}

export function getMeterColor(val, warn = 85, critical = 90, danger = 95) {
  const num = Number(val || 0)
  if (num >= danger) return '#ef4444'
  if (num >= critical) return '#f97316'
  if (num >= warn) return '#f59e0b'
  return '#10b981'
}

export function getUsageToneClass(val, warn = 85, crit = 90) {
  const num = Number(val || 0)
  if (num >= crit) return 'text-rose-400 font-bold'
  if (num >= warn) return 'text-amber-400 font-bold'
  return 'text-gray-200 font-medium'
}

export function getBarFillClass(val, base = 'cyber-bar-fill-cyan', warn = 85, crit = 90) {
  const num = Number(val || 0)
  if (num >= crit) return 'cyber-bar-fill-crimson'
  if (num >= warn) return 'cyber-bar-fill-amber'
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

function _fmtSize(bytes) {
  const n = Number(bytes)
  if (!Number.isFinite(n) || n <= 0) return ''
  const gb = n / (1024 ** 3)
  if (gb >= 1) return `${gb.toFixed(1)} GB`
  const mb = n / (1024 ** 2)
  return `${Math.round(mb)} MB`
}

export function formatIncidentMessage(prob) {
  if (!prob) return ''
  const key = prob.key || ''
  const rawMsg = prob.message || ''
  const ctx = parseIncidentContext(prob)

  if (key === 'apt_updates' || key === 'pkg_updates' || rawMsg.includes('menunggu upgrade') || rawMsg.includes('paket pembaruan')) {
    const count = ctx.upgradable_count ?? (rawMsg.match(/(\d+)/)?.[1] || '')
    return count ? `${count} OS packages pending update` : 'OS packages pending update'
  }

  if (key.startsWith('service_down:')) {
    const svc = ctx.service || key.split(':')[1] || ''
    if (ctx.operator_stopped || rawMsg.includes('stopped by operator')) return `Service ${svc} stopped by operator`
    if (ctx.oom_killed || rawMsg.includes('OOM')) return `Service ${svc} killed by kernel (OOM)`
    return `Service ${svc} is not running`
  }

  if (key.startsWith('service_flapping:')) {
    const svc = ctx.service || key.split(':')[1] || ''
    const cnt = ctx.restarts || (rawMsg.match(/(\d+)x/)?.[1] || '3+')
    return `Service ${svc}: Frequent restarts (${cnt}x in ${ctx.window_min || 10}m)`
  }

  if (key === 'agent_stale') {
    const durMatch = rawMsg.match(/(\d+)\s*(mnt|min|m)/i)
    const dur = durMatch ? `${durMatch[1]}m` : '1m+'
    const reason = ctx.offline_reason || ''
    if (reason === 'operator_reboot' || reason === 'operator_poweroff') {
      return rawMsg || 'Host rebooting/powered off by operator'
    }
    if (reason === 'agent_down' || rawMsg.includes('Host & SSH Reachable') || rawMsg.includes('Host Reachable')) {
      return `Agent down (> ${dur}, ping & SSH OK)`
    }
    if (reason === 'ssh_unreachable' || rawMsg.includes('Ping OK, SSH Unreachable')) {
      return `SSH unreachable (> ${dur}, ping OK)`
    }
    if (reason === 'network_or_host_down' || rawMsg.includes('Ping & SSH Failed') || rawMsg.toLowerCase().includes('offline')) {
      return `Host unreachable: ping & SSH failed (> ${dur})`
    }
    return rawMsg || `Host unreachable (> ${dur})`
  }

  if (key.startsWith('ssh_active_session:')) {
    if (ctx.user && ctx.from_ip) {
      const tty = ctx.tty ? ` (${ctx.tty})` : ''
      return `Active SSH: ${ctx.user} from ${ctx.from_ip}${tty}`
    }
    const m = rawMsg.match(/user\s+'([^']+)'\s+from\s+(\S+)/i)
    if (m) return `Active SSH: ${m[1]} from ${m[2]}`
    const target = key.replace('ssh_active_session:', '')
    return `Active SSH: ${target}`
  }

  if (key === 'failed_logins' && ctx.failed) {
    const ips = Array.isArray(ctx.source_ips)
      ? ctx.source_ips.length
      : (ctx.source_ips && typeof ctx.source_ips === 'object'
          ? Object.keys(ctx.source_ips).length
          : (rawMsg.match(/from\s+(\d+)\s+IP/i)?.[1] || '?'))
    const isBrute = ctx.threshold && ctx.failed >= ctx.threshold
    return `${isBrute ? 'SSH brute-force' : 'Failed SSH logins'}: ${ctx.failed} attempts from ${ips} IP(s)`
  }

  if (key.includes('cpu')) {
    const pct = ctx.cpu_pct ?? (rawMsg.match(/([\d.]+)%/)?.[1] || '')
    const th = ctx.threshold
    const load1 = ctx.load1 ? `load ${Number(ctx.load1).toFixed(2)}` : ''
    const details = [th ? `> ${th}%` : '', load1].filter(Boolean).join(', ')
    return `High CPU usage: ${pct}%${details ? ` (${details})` : ''}`
  }

  if (key.includes('ram')) {
    const pct = ctx.ram_pct ?? (rawMsg.match(/([\d.]+)%/)?.[1] || '')
    const isDanger = key === 'ram_danger' || prob.severity === 'high' || prob.severity === 'danger' || rawMsg.toLowerCase().includes('kritis')
    const usedS = _fmtSize(ctx.used)
    const totS = _fmtSize(ctx.total)
    const sizeStr = usedS && totS ? `${usedS} / ${totS}` : ''
    const details = [sizeStr, ctx.threshold ? `> ${ctx.threshold}%` : ''].filter(Boolean).join(', ')
    return `${isDanger ? 'Critical RAM usage' : 'High RAM usage'}: ${pct}%${details ? ` (${details})` : ''}`
  }

  if (key.includes('swap')) {
    const pct = ctx.swap_pct ?? (rawMsg.match(/([\d.]+)%/)?.[1] || '')
    const usedS = _fmtSize(ctx.used)
    const totS = _fmtSize(ctx.total)
    const sizeStr = usedS && totS ? `${usedS} / ${totS}` : ''
    const details = [sizeStr, ctx.threshold ? `> ${ctx.threshold}%` : ''].filter(Boolean).join(', ')
    return `High swap usage: ${pct}%${details ? ` (${details})` : ''}`
  }

  if (key === 'disk_ro_root' || key.startsWith('disk_ro:')) {
    const mount = ctx.mount || (key === 'disk_ro_root' ? '/' : key.slice('disk_ro:'.length)) || '/'
    return `FS [${mount}]: Mounted read-only (disk/FS error)`
  }

  if (key.startsWith('disk_io_latency:')) {
    const mount = ctx.mount || key.slice('disk_io_latency:'.length) || '/'
    const ms = ctx.await_ms ?? (rawMsg.match(/([\d.]+)\s*ms/)?.[1] || '')
    return `Disk ${mount}: High I/O latency (${ms} ms > ${ctx.threshold || 20} ms)`
  }

  if (key.startsWith('disk_usage:') || key.startsWith('disk_danger:') || key.startsWith('disk_warning:')) {
    const mount = ctx.mount || key.split(':')[1] || '/'
    const pct = ctx.pct ?? (rawMsg.match(/([\d.]+)%/)?.[1] || '')
    const isCrit = key.startsWith('disk_danger:') || prob.severity === 'high' || prob.severity === 'danger' || prob.severity === 'average' || prob.severity === 'critical'
    const totS = _fmtSize(ctx.total)
    const details = [
      pct !== '' ? `${pct}%${ctx.threshold ? ` > ${ctx.threshold}%` : ''}` : '',
      totS ? `total ${totS}` : '',
    ].filter(Boolean).join(', ')
    return `FS [${mount}]: ${isCrit ? 'Space critically low' : 'Disk space high'}${details ? ` (${details})` : ''}`
  }

  if (key.startsWith('oom_kill:')) {
    const proc = ctx.process || key.slice('oom_kill:'.length) || 'process'
    return `Out of memory: '${proc}' killed by kernel (OOM)`
  }

  if (key.startsWith('disk_io_error:')) {
    const dev = ctx.device || key.slice('disk_io_error:'.length) || 'disk'
    return `Disk ${dev}: Hardware I/O error detected`
  }

  if (key === 'kernel_panic') {
    return 'Kernel panic or fatal hardware error (MCE)'
  }

  if (key.startsWith('segfault:')) {
    const proc = ctx.process || key.slice('segfault:'.length) || 'process'
    return `Process '${proc}' crashed (SIGSEGV)`
  }

  if (key.startsWith('fim_anomaly:')) {
    const path = ctx.path || key.slice('fim_anomaly:'.length) || '/'
    const st = String(ctx.status || '').toUpperCase()
    const verb = st === 'MISSING' ? 'missing' : (st === 'ERROR' ? 'unreadable' : 'modified')
    return `File ${verb}: ${path}`
  }

  if (key === 'agent_outdated' && ctx.agent_version && ctx.app_version) {
    return `Agent outdated: v${ctx.agent_version} (server v${ctx.app_version})`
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
  if (k.startsWith('service_flapping:')) return `Service ${k.split(':')[1] || 'unit'} is restarting repeatedly (crash-loop).`
  if (k === 'failed_logins') return 'Repeated failed SSH logins from external IP(s).'
  if (k.includes('pkg_updates') || k.includes('apt_updates')) return 'Pending OS or security package updates available.'
  if (k === 'agent_outdated') return 'pantau-agent is running an older version than Pantau Server.'
  if (k.startsWith('fim_anomaly:')) return 'Monitored file differs from its integrity baseline.'
  if (k.startsWith('oom_kill:')) return 'Kernel OOM killer terminated a process due to memory exhaustion.'
  if (k.startsWith('disk_io_latency:')) return `Storage ${k.slice('disk_io_latency:'.length) || '/'} has sustained high I/O wait latency.`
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

  if (key.startsWith('service_flapping:')) {
    const svc = key.split(':')[1] || 'service'
    return `Inspect crash logs: sudo journalctl -u ${svc} -n 50 --no-pager`
  }

  if (key.startsWith('disk_io_latency:')) {
    return rawTip || 'Check heavy disk I/O processes: sudo iotop -ao -d 2 or iostat -xz 1 3'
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
