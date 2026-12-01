/**
 * CSV & Print-to-PDF Report Export Utilities (Zero External Dependencies).
 */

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
}

/**
 * Open a clean A4 print-ready SLA & Asset Health Report window for Save-as-PDF or printing.
 */
export function printSlaReportHtml(report, scope = 'servers') {
  if (!report) return
  const s = report.summary || {}
  const sev = s.severity || {}
  const fmtDate = (iso) => (iso ? new Date(iso).toLocaleString() : '-')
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
      <h1 class="title">PANTAU SERVER — ${isEp ? 'ENDPOINT SLA &amp; AVAILABILITY' : 'SERVER SLA &amp; HEALTH'} REPORT</h1>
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
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => win.print(), 250)
}
