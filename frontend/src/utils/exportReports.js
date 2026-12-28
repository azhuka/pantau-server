/**
 * CSV & Print-to-PDF Report Export Utilities (Zero External Dependencies).
 */

import { parseUtcDate } from './formatters'

const FORMULA_PREFIX_RE = /^[=+\-@\t\r]/

function escapeCsvCell(val) {
  let s = val == null ? '' : String(val)
  if (FORMULA_PREFIX_RE.test(s)) {
    s = `'${s}`
  }
  if (s.includes('"') || s.includes(',') || s.includes('\n') || s.includes('\r')) {
    return `"${s.replace(/"/g, '""')}"`
  }
  return s
}

/**
 * Download a UTF-8 BOM CSV file with Excel-safe formula-injection escaping.
 */
export function exportCsv(filename, headers, rows) {
  const lines = [headers.map(escapeCsvCell).join(',')]
  for (const row of rows) {
    lines.push(row.map(escapeCsvCell).join(','))
  }
  const csvContent = `\ufeff${lines.join('\r\n')}`
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function escHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/**
 * Open a clean A4 print-ready SLA & Asset Health Report window for Save-as-PDF or printing.
 */
export function printSlaReportHtml(report, scope = 'servers') {
  if (!report) return
  const s = report.summary || {}
  const sev = s.severity || {}
  const fmtDate = (iso) => (iso ? parseUtcDate(iso).toLocaleString() : '-')
  const fmtPct = (v) => (v == null ? '-' : `${Number(v).toFixed(1)}%`)
  const isEp = scope === 'endpoints'
  const eps = report.endpoints || []
  const epUp = eps.filter((e) => e.status === 'UP').length
  const epAvail = eps.length ? ((epUp / eps.length) * 100).toFixed(1) : '100.0'

  const assetRowsHtml = (report.assets || []).map((a) => `
    <tr>
      <td><strong>${escHtml(a.hostname)}</strong><br><span class="muted">${escHtml(a.ip_address)}</span></td>
      <td>${escHtml(a.group_name)}</td>
      <td>${escHtml(a.os_label)}</td>
      <td><span class="badge ${a.is_online ? 'up' : 'down'}">${a.is_online ? 'ONLINE' : 'OFFLINE'}</span></td>
      <td class="num">${fmtPct(a.cpu_avg)} / ${fmtPct(a.cpu_max)}</td>
      <td class="num">${fmtPct(a.ram_avg)} / ${fmtPct(a.ram_max)}</td>
      <td class="num">${fmtPct(a.disk_pct)}</td>
      <td class="num">${a.incidents_total} (${a.incidents_active} active)</td>
    </tr>
  `).join('')

  const epRowsHtml = eps.map((e) => `
    <tr>
      <td><strong>${escHtml(e.name)}</strong></td>
      <td>${escHtml(e.type)}</td>
      <td>${escHtml(e.target)}</td>
      <td><span class="badge ${e.status === 'UP' ? 'up' : 'down'}">${escHtml(e.status)}</span></td>
      <td class="num">${e.latency_ms != null ? `${e.latency_ms} ms` : '-'}</td>
    </tr>
  `).join('')

  const kpisHtml = isEp
    ? `<div class="kpis" style="grid-template-columns:repeat(3,1fr)">
         <div class="kpi"><div class="kpi-lbl">Endpoint Availability</div><div class="kpi-val">${epUp} / ${eps.length} (${epAvail}%)</div></div>
         <div class="kpi"><div class="kpi-lbl">Unreachable / Down</div><div class="kpi-val">${eps.length - epUp}</div></div>
         <div class="kpi"><div class="kpi-lbl">Total Active Probes</div><div class="kpi-val">${eps.length}</div></div>
       </div>`
    : `<div class="kpis">
         <div class="kpi"><div class="kpi-lbl">Servers Online</div><div class="kpi-val">${s.online_assets ?? 0} / ${s.total_assets ?? 0} (${fmtPct(s.availability_pct)})</div></div>
         <div class="kpi"><div class="kpi-lbl">Total Incidents</div><div class="kpi-val">${s.total_incidents ?? 0} (${s.active_incidents ?? 0} active)</div></div>
         <div class="kpi"><div class="kpi-lbl">Severity Breakdown</div><div class="kpi-val" style="font-size:11px">D:${sev.danger ?? 0} · C:${sev.critical ?? 0} · W:${sev.warning ?? 0} · I:${sev.info ?? 0}</div></div>
         <div class="kpi"><div class="kpi-lbl">Resolved Incidents</div><div class="kpi-val">${s.resolved_incidents ?? 0}</div></div>
         <div class="kpi"><div class="kpi-lbl">Mean Time to Recovery</div><div class="kpi-val">${s.mttr_minutes != null ? `${s.mttr_minutes} min` : '-'}</div></div>
       </div>`

  const tableHtml = isEp
    ? `<h3>Synthetic Endpoint Probes</h3><table><thead><tr><th>Endpoint</th><th>Type</th><th>Target</th><th>Status</th><th class="num">Latency</th></tr></thead><tbody>${epRowsHtml || '<tr><td colspan="5" class="muted">No endpoints found.</td></tr>'}</tbody></table>`
    : `<h3>Server Health &amp; Resource Utilization</h3><table><thead><tr><th>Server / IP</th><th>Group</th><th>OS</th><th>Status</th><th class="num">CPU Avg / Max</th><th class="num">RAM Avg / Max</th><th class="num">Disk Max</th><th class="num">Incidents</th></tr></thead><tbody>${assetRowsHtml || '<tr><td colspan="8" class="muted">No servers found.</td></tr>'}</tbody></table>`

  const html = `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<title>Pantau Server - SLA &amp; Asset Health Report (${escHtml(report.range)})</title>
<style>
  @page { size: A4 landscape; margin: 14mm; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; margin: 0; font-size: 11px; line-height: 1.45; }
  .header { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #0284c7; padding-bottom: 10px; margin-bottom: 14px; }
  .title { font-size: 18px; font-weight: 800; color: #0f172a; margin: 0; }
  .sub { font-size: 11px; color: #475569; margin-top: 2px; }
  .meta { text-align: right; font-size: 10px; color: #475569; }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-bottom: 14px; }
  .kpi { border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; background: #f8fafc; }
  .kpi-lbl { font-size: 9.5px; text-transform: uppercase; color: #64748b; font-weight: 700; }
  .kpi-val { font-size: 16px; font-weight: 800; color: #0f172a; margin-top: 2px; }
  h3 { font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; color: #0369a1; margin: 14px 0 6px; }
  table { width: 100%; border-collapse: collapse; font-size: 10.5px; }
  th { background: #f1f5f9; color: #334155; text-align: left; padding: 6px 8px; border-bottom: 1.5px solid #cbd5e1; font-size: 9.5px; text-transform: uppercase; }
  td { padding: 5px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: middle; }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  .muted { color: #64748b; font-size: 9.5px; }
  .badge { display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 9px; font-weight: 700; }
  .badge.up { background: #dcfce7; color: #166534; }
  .badge.down { background: #fee2e2; color: #991b1b; }
</style>
</head>
<body>
  <div class="header">
    <div>
      <h1 class="title">PANTAU SERVER: ${isEp ? 'ENDPOINT SLA &amp; AVAILABILITY' : 'SERVER SLA &amp; HEALTH'} REPORT</h1>
      <div class="sub">Period: ${escHtml(fmtDate(report.period_start))} to ${escHtml(fmtDate(report.period_end))} (${escHtml(report.range)})</div>
    </div>
    <div class="meta">
      <div>Generated: ${escHtml(fmtDate(report.generated_at))}</div>
      <div>Prepared by: ${escHtml(report.generated_by)}</div>
    </div>
  </div>
  ${kpisHtml}
  ${tableHtml}
</body>
</html>`

  const win = window.open('', '_blank', 'width=1100,height=780')
  if (!win) return
  win.opener = null
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => win.print(), 250)
}

function fmtBytesShort(b) {
  const n = Number(b || 0)
  if (n >= 1024 ** 3) return `${(n / 1024 ** 3).toFixed(1)} GB`
  if (n >= 1024 ** 2) return `${(n / 1024 ** 2).toFixed(1)} MB`
  return `${n} B`
}

/**
 * Export comprehensive per-server report as structured multi-section CSV.
 */
export function exportServerHostReportCsv(report) {
  if (!report || !report.host) return
  const h = report.host
  const p = report.performance || {}
  const sec = report.security || {}
  const rows = [
    ['SECTION', 'KEY', 'VALUE', 'EXTRA'],
    ['HOST', 'Hostname / IP', h.hostname, h.ip_address],
    ['HOST', 'Group / Platform', h.group_name, h.platform],
    ['HOST', 'OS / Kernel', h.os_label, h.kernel],
    ['HOST', 'CPU / RAM', `${h.cpu_model} (${h.cpu_cores || '-'} cores)`, fmtBytesShort(h.ram_total_bytes)],
    ['HOST', 'Agent / Status', `v${h.agent_version}`, h.is_online ? 'ONLINE' : 'OFFLINE'],
    ['PERFORMANCE', `Range (${report.range})`, `CPU Avg ${p.cpu_avg ?? '-'}% / Max ${p.cpu_max ?? '-'}%`, `RAM Avg ${p.ram_avg ?? '-'}% / Max ${p.ram_max ?? '-'}%`],
    ['PERFORMANCE', 'Load & Disk', `Load1 Avg ${p.load1_avg ?? '-'} / Max ${p.load1_max ?? '-'}`, `Disk Max ${p.disk_pct ?? '-'}%`],
    ['SECURITY', 'Posture', `Pending Upgrades: ${sec.apt_upgradable ?? 0}`, `Ports: ${sec.listening_ports ?? 0} | SSL: ${sec.ssl_certs ?? 0} | FIM Unacked: ${sec.fim_unacked ?? 0}`],
  ]
  for (const dk of report.hardware_disks || []) {
    rows.push(['HARDWARE_DISK', dk.device, `${dk.model} (${dk.type})`, `Size: ${fmtBytesShort(dk.size_bytes)} | SMART: ${dk.smart_health} | Temp: ${dk.temp_c ?? '-'}C`])
  }
  for (const d of report.storage || []) {
    rows.push(['STORAGE', d.mount, `${d.used_pct}% used`, `${fmtBytesShort(d.used_bytes)} / ${fmtBytesShort(d.total_bytes)} (${d.fs})`])
  }
  for (const n of report.network || []) {
    rows.push(['NETWORK', n.iface, n.is_up ? 'UP' : 'DOWN', `MAC ${n.mac} | IPs ${(n.ip_addrs || []).join(', ') || '-'} | RX ${n.rx_rate} B/s (${fmtBytesShort(n.rx_total)}) | TX ${n.tx_rate} B/s (${fmtBytesShort(n.tx_total)}) | Speed ${n.speed}`])
  }
  for (const s of report.services || []) {
    rows.push(['SERVICE', s.service_name, s.status, `Port ${s.port ?? '-'} | Uptime ${s.uptime_pct ?? '-'}% | Conns ${s.connections} | RT ${s.response_time_ms ?? '-'}ms`])
  }
  for (const pt of report.listening_ports || []) {
    rows.push(['PORT', `${pt.proto} ${pt.ip}:${pt.port}`, pt.scope, `${pt.process} (PID ${pt.pid ?? '-'})`])
  }
  rows.push(['FIREWALL', report.firewall?.backend || '-', report.firewall?.status || '-', `Rules: ${report.firewall?.rules_count ?? 0} | Blocked IPs: ${(report.firewall?.blocked_ips || []).length}`])
  for (const rl of report.firewall?.rules || []) {
    rows.push(['FIREWALL_RULE', report.firewall?.backend || '-', typeof rl === 'string' ? rl : JSON.stringify(rl), ''])
  }
  for (const ip of report.firewall?.blocked_ips || []) {
    rows.push(['FIREWALL_BLOCKED_IP', ip, 'BLOCKED', ''])
  }
  for (const ac of report.accounts || []) {
    rows.push(['ACCOUNT', ac.user, ac.is_sudo ? 'SUDO' : 'USER', `UID ${ac.uid} | Shell ${ac.shell} | Locked: ${ac.is_locked ? 'Yes' : 'No'} | Sessions: ${ac.active_sessions}`])
  }
  for (const pk of report.pending_packages || []) {
    rows.push(['PACKAGE_UPDATE', pk.name, pk.version, 'Pending upgrade'])
  }
  for (const sc of report.ssl_certs || []) {
    rows.push(['SSL_CERT', sc.domains, sc.status, `Days left: ${sc.days_left ?? '-'} | Not After: ${sc.not_after} | Path: ${sc.path}`])
  }
  for (const cj of report.cron?.jobs || []) {
    rows.push(['CRON_JOB', cj.schedule || '-', cj.user || '-', `${cj.command || ''} (${cj.source || '-'})`])
  }
  for (const tm of report.cron?.timers || []) {
    rows.push(['SYSTEMD_TIMER', tm.timer || '-', tm.activates || '-', tm.raw || ''])
  }
  for (const pr of report.top_processes || []) {
    rows.push(['TOP_CPU_PROC', `${pr.comm} (PID ${pr.pid})`, `${pr.cpu}% CPU`, `MEM ${pr.mem}% | User ${pr.user} | State ${pr.state}`])
  }
  for (const pr of report.top_mem_processes || []) {
    rows.push(['TOP_MEM_PROC', `${pr.comm} (PID ${pr.pid})`, `${pr.mem}% MEM`, `CPU ${pr.cpu}% | User ${pr.user} | State ${pr.state}`])
  }
  for (const fp of report.fim?.paths || []) {
    rows.push(['FIM_PATH', fp.path, fp.status, `SHA256: ${fp.sha256} | Checked: ${fp.last_checked}`])
  }
  for (const fe of report.fim?.events || []) {
    rows.push(['FIM_EVENT', fe.path, fe.event_type, `Ack: ${fe.acknowledged ? 'Yes' : 'No'} | At: ${fe.detected_at}`])
  }
  for (const act of report.action_history || []) {
    rows.push(['ACTION_HISTORY', act.action_label || act.action, `${act.user || 'System'} (${act.status || 'INFO'})`, `Target: ${act.target || '-'} | Result: ${act.result || '-'} | At: ${act.time || '-'}`])
  }
  const day = new Date().toISOString().slice(0, 10)
  exportCsv(`pantau-host-report-${h.hostname}-${report.range}-${day}.csv`, ['Section', 'Item', 'Value', 'Details'], rows.slice(1))
}

export function exportServerIncidentsReportCsv(report) {
  if (!report || !report.host) return
  const h = report.host
  const inc = report.incident_summary || {}
  const sev = inc.severity || {}
  const rows = [
    ['SUMMARY', h.hostname, h.ip_address, `Period: ${report.range}`, `Total: ${inc.total_incidents ?? 0} | Active: ${inc.active_incidents ?? 0} | Resolved: ${inc.resolved_incidents ?? 0} | MTTR: ${inc.mttr_minutes ?? '-'}m | Danger: ${sev.danger ?? 0} Critical: ${sev.critical ?? 0} Warning: ${sev.warning ?? 0} Info: ${sev.info ?? 0}`, '', ''],
  ]
  for (const i of report.incidents || []) {
    rows.push([`#${i.id}`, i.status, i.severity, i.message, i.started_at || '', i.resolved_at || '-', i.acknowledged_by || '-'])
  }
  const day = new Date().toISOString().slice(0, 10)
  exportCsv(`pantau-incident-report-${h.hostname}-${report.range}-${day}.csv`, ['ID', 'Status', 'Severity', 'Description', 'Started At', 'Resolved At', 'Acknowledged By'], rows)
}

/**
 * Open an A4 print-ready HTML/PDF host identity, state & activity report for a single server.
 */
export function printServerHostReportHtml(report) {
  if (!report || !report.host) return
  const h = report.host
  const p = report.performance || {}
  const sec = report.security || {}
  const inc = report.incident_summary || {}
  const fmtDate = (iso) => (iso ? parseUtcDate(iso).toLocaleString() : '-')
  const fmtPct = (v) => (v == null ? '-' : `${Number(v).toFixed(1)}%`)

  const storageHtml = (report.storage || []).map((d) => `
    <tr><td><strong>${escHtml(d.mount)}</strong></td><td>${escHtml(d.fs)}</td><td class="num">${fmtBytesShort(d.total_bytes)}</td><td class="num">${fmtBytesShort(d.used_bytes)}</td><td class="num">${fmtPct(d.used_pct)}</td></tr>
  `).join('')

  const netHtml = (report.network || []).map((n) => `
    <tr><td><strong>${escHtml(n.iface)}</strong></td><td><span class="badge ${n.is_up ? 'up' : 'down'}">${n.is_up ? 'UP' : 'DOWN'}</span></td><td>${escHtml(n.mac)}</td><td>${escHtml((n.ip_addrs || []).join(', ') || '-')}</td><td>${escHtml(n.speed)}</td><td class="num">${Math.round(n.rx_rate)} / ${Math.round(n.tx_rate)} B/s</td></tr>
  `).join('')

  const svcHtml = (report.services || []).map((s) => `
    <tr><td><strong>${escHtml(s.service_name)}</strong></td><td class="num">${s.port ?? '-'}</td><td><span class="badge ${s.status === 'UP' ? 'up' : 'down'}">${escHtml(s.status)}</span></td><td class="num">${s.uptime_pct != null ? `${s.uptime_pct}%` : '-'}</td><td class="num">${s.connections}</td><td class="num">${s.response_time_ms != null ? `${s.response_time_ms} ms` : '-'}</td></tr>
  `).join('')

  const hwDiskHtml = (report.hardware_disks || []).map((dk) => `
    <tr><td><strong>${escHtml(dk.device)}</strong></td><td>${escHtml(dk.type)}</td><td>${escHtml(dk.model)}</td><td class="num">${fmtBytesShort(dk.size_bytes)}</td><td>${escHtml(dk.smart_health)}</td><td class="num">${dk.temp_c != null ? `${dk.temp_c}°C` : '-'}</td></tr>
  `).join('')

  const portsHtml = (report.listening_ports || []).map((pt) => `
    <tr><td>${escHtml(pt.proto)}</td><td>${escHtml(pt.ip)}:${pt.port ?? '-'}</td><td>${escHtml(pt.scope)}</td><td>${escHtml(pt.process)}</td><td class="num">${pt.pid ?? '-'}</td></tr>
  `).join('')

  const fwRulesHtml = (report.firewall?.rules || []).map((r) => `
    <tr><td>${escHtml(typeof r === 'string' ? r : JSON.stringify(r))}</td></tr>
  `).join('')

  const procCpuHtml = (report.top_processes || []).map((pr) => `
    <tr><td>${pr.pid}</td><td><strong>${escHtml(pr.comm)}</strong></td><td>${escHtml(pr.user)}</td><td>${escHtml(pr.state)}</td><td class="num">${pr.cpu}%</td><td class="num">${pr.mem}%</td></tr>
  `).join('')

  const cronHtml = (report.cron?.jobs || []).map((cj) => `
    <tr><td><code>${escHtml(cj.schedule || '-')}</code></td><td>${escHtml(cj.user || '-')}</td><td>${escHtml(cj.command || '-')}</td><td>${escHtml(cj.source || '-')}</td></tr>
  `).join('')

  const timerHtml = (report.cron?.timers || []).map((tm) => `
    <tr><td><strong>${escHtml(tm.timer || '-')}</strong></td><td>${escHtml(tm.activates || '-')}</td></tr>
  `).join('')

  const acctHtml = (report.accounts || []).map((a) => `
    <tr><td><strong>${escHtml(a.user)}</strong></td><td class="num">${a.uid ?? '-'}</td><td>${escHtml(a.shell)}</td><td>${a.is_sudo ? 'YES' : 'NO'}</td><td>${a.is_locked ? 'LOCKED' : 'ACTIVE'}</td><td class="num">${a.active_sessions}</td></tr>
  `).join('')

  const pkgHtml = (report.pending_packages || []).map((pk) => `
    <tr><td><strong>${escHtml(pk.name)}</strong></td><td>${escHtml(pk.version)}</td></tr>
  `).join('')

  const sslHtml = (report.ssl_certs || []).map((c) => `
    <tr><td>${escHtml(c.domains)}</td><td>${escHtml(c.path)}</td><td><span class="badge ${c.status === 'VALID' ? 'up' : 'down'}">${escHtml(c.status)}</span></td><td class="num">${c.days_left ?? '-'} d</td></tr>
  `).join('')

  const fimHtml = (report.fim?.paths || []).map((fp) => `
    <tr><td>${escHtml(fp.path)}</td><td>${escHtml(fp.status)}</td><td>${escHtml(fp.sha256)}</td><td>${escHtml(fmtDate(fp.last_checked))}</td></tr>
  `).join('')

  const fimEvHtml = (report.fim?.events || []).map((ev) => `
    <tr><td>${escHtml(ev.path)}</td><td>${escHtml(ev.event_type)}</td><td>${ev.acknowledged ? 'ACK' : 'UNACK'}</td><td>${escHtml(fmtDate(ev.detected_at))}</td></tr>
  `).join('')

  const actHtml = (report.action_history || []).map((act) => `
    <tr><td>${escHtml(fmtDate(act.time))}</td><td><strong>${escHtml(act.user || 'System')}</strong></td><td>${escHtml(act.action_label || act.action)}</td><td>${escHtml(act.target || '-')}</td><td>${escHtml((act.status || 'INFO').toUpperCase())}</td><td>${escHtml(act.result || '-')}</td></tr>
  `).join('')

  const incHtml = (report.incidents || []).map((i) => `
    <tr><td><span class="badge ${i.status === 'CLOSED' ? 'up' : 'down'}">${escHtml(i.status)}</span></td><td>${escHtml(i.severity)}</td><td>${escHtml(i.message)}</td><td>${escHtml(fmtDate(i.started_at))}</td><td>${escHtml(i.resolved_at ? fmtDate(i.resolved_at) : '-')}</td></tr>
  `).join('')

  const html = `<!DOCTYPE html><html><head><meta charset="utf-8" /><title>Server Report - ${escHtml(h.hostname)}</title><style>
  @page { size: A4 portrait; margin: 12mm; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; margin: 0; font-size: 10.5px; line-height: 1.4; }
  .header { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #0284c7; padding-bottom: 8px; margin-bottom: 12px; }
  .title { font-size: 16px; font-weight: 800; margin: 0; } .sub { font-size: 10.5px; color: #475569; margin-top: 2px; } .meta { text-align: right; font-size: 9.5px; color: #475569; }
  .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
  .box { border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px 9px; background: #f8fafc; }
  .lbl { font-size: 9px; text-transform: uppercase; color: #64748b; font-weight: 700; } .val { font-size: 13px; font-weight: 800; margin-top: 2px; }
  h3 { font-size: 11px; text-transform: uppercase; color: #0369a1; margin: 12px 0 5px; border-bottom: 1px solid #e2e8f0; padding-bottom: 2px; }
  table { width: 100%; border-collapse: collapse; font-size: 10px; margin-bottom: 8px; }
  th { background: #f1f5f9; color: #334155; text-align: left; padding: 5px 6px; border-bottom: 1px solid #cbd5e1; font-size: 9px; text-transform: uppercase; }
  td { padding: 4px 6px; border-bottom: 1px solid #e2e8f0; } .num { text-align: right; } .muted { color: #64748b; }
  .badge { display: inline-block; padding: 1px 5px; border-radius: 3px; font-size: 8.5px; font-weight: 700; }
  .badge.up { background: #dcfce7; color: #166534; } .badge.down { background: #fee2e2; color: #991b1b; }
  </style></head><body>
  <div class="header">
    <div><h1 class="title">HOST IDENTITY &amp; SYSTEM STATE REPORT: ${escHtml(h.hostname)}</h1>
    <div class="sub">${escHtml(h.ip_address)} · ${escHtml(h.os_label)} · Kernel ${escHtml(h.kernel)} · Agent v${escHtml(h.agent_version)} · Period: ${escHtml(report.range)}</div></div>
    <div class="meta"><div>Generated: ${escHtml(fmtDate(report.generated_at))}</div><div>Prepared by: ${escHtml(report.generated_by)}</div></div>
  </div>
  <div class="grid">
    <div class="box"><div class="lbl">CPU (${h.cpu_cores || '-'} Cores)</div><div class="val">${fmtPct(p.cpu_avg)} avg / ${fmtPct(p.cpu_max)} max</div></div>
    <div class="box"><div class="lbl">Memory (${fmtBytesShort(h.ram_total_bytes)})</div><div class="val">${fmtPct(p.ram_avg)} avg / ${fmtPct(p.ram_max)} max</div></div>
    <div class="box"><div class="lbl">Services &amp; Ports</div><div class="val">${(report.services || []).length} services · ${sec.listening_ports ?? 0} ports</div></div>
    <div class="box"><div class="lbl">Security &amp; Packages</div><div class="val">${sec.apt_upgradable ?? 0} updates · ${sec.fim_unacked ?? 0} FIM alerts</div></div>
  </div>
  <h3>Hardware &amp; Host Identity</h3>
  <table><tbody>
    <tr><td><strong>CPU Model</strong></td><td>${escHtml(h.cpu_model)}</td><td><strong>Platform / Group</strong></td><td>${escHtml(h.platform)} (${escHtml(h.vendor)}) / ${escHtml(h.group_name)}</td></tr>
    <tr><td><strong>Architecture / Procs</strong></td><td>${escHtml(h.arch)} · ${h.procs ?? 0} procs</td><td><strong>Proxmox HA / Maint</strong></td><td>${h.is_proxmox_ha ? 'YES' : 'NO'} / ${h.is_maintenance ? 'YES' : 'NO'}</td></tr>
    <tr><td><strong>Status</strong></td><td>${h.is_online ? 'ONLINE' : 'OFFLINE'}${h.is_maintenance ? ' (MAINTENANCE)' : ''}</td><td><strong>Firewall</strong></td><td>${escHtml(report.firewall?.backend || '-')} (${escHtml(report.firewall?.status || '-')}) · ${report.firewall?.rules_count ?? 0} rules</td></tr>
  </tbody></table>
  ${hwDiskHtml ? `<h3>Physical Disks &amp; SMART Health</h3><table><thead><tr><th>Device</th><th>Type</th><th>Model</th><th class="num">Size</th><th>SMART</th><th class="num">Temp</th></tr></thead><tbody>${hwDiskHtml}</tbody></table>` : ''}
  <h3>Storage Partitions</h3><table><thead><tr><th>Mount</th><th>Filesystem</th><th class="num">Total</th><th class="num">Used</th><th class="num">Util (%)</th></tr></thead><tbody>${storageHtml || '<tr><td colspan="5" class="muted">No storage data.</td></tr>'}</tbody></table>
  <h3>Network Interfaces</h3><table><thead><tr><th>Interface</th><th>Status</th><th>MAC</th><th>IP Addresses</th><th>Speed</th><th class="num">RX / TX Rate</th></tr></thead><tbody>${netHtml || '<tr><td colspan="6" class="muted">No network interfaces.</td></tr>'}</tbody></table>
  <h3>Monitored Services</h3><table><thead><tr><th>Service</th><th class="num">Port</th><th>Status</th><th class="num">Uptime</th><th class="num">Conns</th><th class="num">RT</th></tr></thead><tbody>${svcHtml || '<tr><td colspan="6" class="muted">No monitored services.</td></tr>'}</tbody></table>
  ${procCpuHtml ? `<h3>Top Processes (CPU)</h3><table><thead><tr><th>PID</th><th>Command</th><th>User</th><th>State</th><th class="num">CPU %</th><th class="num">MEM %</th></tr></thead><tbody>${procCpuHtml}</tbody></table>` : ''}
  <h3>Listening Ports (${(report.listening_ports || []).length})</h3><table><thead><tr><th>Proto</th><th>Bind</th><th>Scope</th><th>Process</th><th class="num">PID</th></tr></thead><tbody>${portsHtml || '<tr><td colspan="5" class="muted">No listening ports.</td></tr>'}</tbody></table>
  ${fwRulesHtml ? `<h3>Firewall Rules (${report.firewall?.rules_count ?? 0})</h3><table><thead><tr><th>Rule</th></tr></thead><tbody>${fwRulesHtml}</tbody></table>` : ''}
  <h3>User Accounts (${(report.accounts || []).length})</h3><table><thead><tr><th>User</th><th class="num">UID</th><th>Shell</th><th>Sudo</th><th>Status</th><th class="num">Sessions</th></tr></thead><tbody>${acctHtml || '<tr><td colspan="6" class="muted">No accounts.</td></tr>'}</tbody></table>
  ${pkgHtml ? `<h3>Pending OS Package Upgrades (${(report.pending_packages || []).length})</h3><table><thead><tr><th>Package</th><th>Target Version</th></tr></thead><tbody>${pkgHtml}</tbody></table>` : ''}
  ${sslHtml ? `<h3>SSL Certificates (${(report.ssl_certs || []).length})</h3><table><thead><tr><th>Domains</th><th>Path</th><th>Status</th><th class="num">Days Left</th></tr></thead><tbody>${sslHtml}</tbody></table>` : ''}
  ${cronHtml ? `<h3>Scheduled Cron Jobs (${report.cron?.jobs_count ?? 0})</h3><table><thead><tr><th>Schedule</th><th>User</th><th>Command</th><th>Source</th></tr></thead><tbody>${cronHtml}</tbody></table>` : ''}
  ${timerHtml ? `<h3>Systemd Timers (${report.cron?.timers_count ?? 0})</h3><table><thead><tr><th>Timer</th><th>Activates</th></tr></thead><tbody>${timerHtml}</tbody></table>` : ''}
  ${fimHtml ? `<h3>File Integrity Monitoring (${(report.fim?.paths || []).length} Paths)</h3><table><thead><tr><th>Path</th><th>Status</th><th>SHA-256</th><th>Last Checked</th></tr></thead><tbody>${fimHtml}</tbody></table>` : ''}
  ${fimEvHtml ? `<h3>FIM Change Events (${(report.fim?.events || []).length})</h3><table><thead><tr><th>Path</th><th>Event</th><th>Status</th><th>Detected At</th></tr></thead><tbody>${fimEvHtml}</tbody></table>` : ''}
  ${incHtml ? `<h3>Incidents (${(report.incidents || []).length})</h3><table><thead><tr><th>Status</th><th>Severity</th><th>Message</th><th>Started At</th><th>Resolved At</th></tr></thead><tbody>${incHtml}</tbody></table>` : ''}
  ${actHtml ? `<h3>Action History (${(report.action_history || []).length})</h3><table><thead><tr><th>Time</th><th>Operator</th><th>Action</th><th>Target</th><th>Status</th><th>Result</th></tr></thead><tbody>${actHtml}</tbody></table>` : ''}
  </body></html>`

  const win = window.open('', '_blank', 'width=980,height=820')
  if (!win) return
  win.opener = null
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => win.print(), 250)
}

/**
 * Open an A4 print-ready HTML/PDF incident history report for a single server.
 */
export function printServerIncidentsReportHtml(report) {
  if (!report || !report.host) return
  const h = report.host
  const inc = report.incident_summary || {}
  const sev = inc.severity || {}
  const fmtDate = (iso) => (iso ? parseUtcDate(iso).toLocaleString() : '-')
  const incHtml = (report.incidents || []).map((i) => `
    <tr><td>#${i.id}</td><td><span class="badge ${i.status === 'CLOSED' ? 'up' : 'down'}">${escHtml(i.status)}</span></td><td>${escHtml(i.severity)}</td><td>${escHtml(i.message)}</td><td>${escHtml(fmtDate(i.started_at))}</td><td>${escHtml(i.resolved_at ? fmtDate(i.resolved_at) : '-')}</td><td>${escHtml(i.acknowledged_by || '-')}</td></tr>
  `).join('')

  const html = `<!DOCTYPE html><html><head><meta charset="utf-8" /><title>Incident History Report - ${escHtml(h.hostname)}</title><style>
  @page { size: A4 portrait; margin: 12mm; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; margin: 0; font-size: 10.5px; line-height: 1.4; }
  .header { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #0284c7; padding-bottom: 8px; margin-bottom: 12px; }
  .title { font-size: 16px; font-weight: 800; margin: 0; } .sub { font-size: 10.5px; color: #475569; margin-top: 2px; } .meta { text-align: right; font-size: 9.5px; color: #475569; }
  .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
  .box { border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px 9px; background: #f8fafc; }
  .lbl { font-size: 9px; text-transform: uppercase; color: #64748b; font-weight: 700; } .val { font-size: 13px; font-weight: 800; margin-top: 2px; }
  h3 { font-size: 11px; text-transform: uppercase; color: #0369a1; margin: 12px 0 5px; border-bottom: 1px solid #e2e8f0; padding-bottom: 2px; }
  table { width: 100%; border-collapse: collapse; font-size: 10px; margin-bottom: 8px; }
  th { background: #f1f5f9; color: #334155; text-align: left; padding: 5px 6px; border-bottom: 1px solid #cbd5e1; font-size: 9px; text-transform: uppercase; }
  td { padding: 4px 6px; border-bottom: 1px solid #e2e8f0; } .muted { color: #64748b; }
  .badge { display: inline-block; padding: 1px 5px; border-radius: 3px; font-size: 8.5px; font-weight: 700; }
  .badge.up { background: #dcfce7; color: #166534; } .badge.down { background: #fee2e2; color: #991b1b; }
  </style></head><body>
  <div class="header">
    <div><h1 class="title">SERVER INCIDENT HISTORY REPORT: ${escHtml(h.hostname)}</h1>
    <div class="sub">${escHtml(h.ip_address)} · Group: ${escHtml(h.group_name)} · Period: ${escHtml(report.range)}</div></div>
    <div class="meta"><div>Generated: ${escHtml(fmtDate(report.generated_at))}</div><div>Prepared by: ${escHtml(report.generated_by)}</div></div>
  </div>
  <div class="grid">
    <div class="box"><div class="lbl">Total Incidents</div><div class="val">${inc.total_incidents ?? 0}</div></div>
    <div class="box"><div class="lbl">Active / Resolved</div><div class="val">${inc.active_incidents ?? 0} / ${inc.resolved_incidents ?? 0}</div></div>
    <div class="box"><div class="lbl">MTTR</div><div class="val">${inc.mttr_minutes != null ? `${inc.mttr_minutes} min` : '-'}</div></div>
    <div class="box"><div class="lbl">Severity Breakdown</div><div class="val">D:${sev.danger ?? 0} C:${sev.critical ?? 0} W:${sev.warning ?? 0} I:${sev.info ?? 0}</div></div>
  </div>
  <h3>All Recorded Incidents (${(report.incidents || []).length})</h3>
  <table><thead><tr><th>ID</th><th>Status</th><th>Severity</th><th>Description</th><th>Started</th><th>Resolved</th><th>Acknowledged By</th></tr></thead>
  <tbody>${incHtml || '<tr><td colspan="7" class="muted">No incidents</td></tr>'}</tbody></table>
  </body></html>`

  const win = window.open('', '_blank', 'width=980,height=820')
  if (!win) return
  win.opener = null
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => win.print(), 250)
}
