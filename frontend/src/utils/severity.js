/**
 * Single source of truth for incident severity normalization and display metadata.
 * Active incidents consist strictly of: high, average, warning.
 * `info` is non-incident informational status (excluded from active incident totals & MTTR).
 */

export const INCIDENT_SEVERITIES = ['high', 'average', 'warning']

export function normalizeSeverity(raw) {
  const v = String(raw || 'info').trim().toLowerCase()
  if (v === 'danger') return 'high'
  if (v === 'critical') return 'average'
  if (v === 'high' || v === 'average' || v === 'warning' || v === 'info') return v
  return 'info'
}

export function isIncidentSeverity(raw) {
  return INCIDENT_SEVERITIES.includes(normalizeSeverity(raw))
}

export function isActiveIncident(prob) {
  if (!prob) return false
  const active = Boolean(prob.is_active || !prob.resolved_at)
  return active && !prob.is_ignored && isIncidentSeverity(prob.severity)
}

export const SEVERITY_META = {
  high: {
    key: 'high',
    labelKey: 'sev_high',
    titleKey: 'sdm_title_high',
    dotClass: 'bg-rose-400',
    tileActiveClass: 'bg-rose-950/90 border-rose-500 text-rose-300 font-bold',
    panelBorderClass: 'border-rose-500/60',
    badgeVariant: 'danger',
  },
  average: {
    key: 'average',
    labelKey: 'sev_average',
    titleKey: 'sdm_title_average',
    dotClass: 'bg-orange-400',
    tileActiveClass: 'bg-orange-950/90 border-orange-500 text-orange-300 font-bold',
    panelBorderClass: 'border-orange-500/60',
    badgeVariant: 'critical',
  },
  warning: {
    key: 'warning',
    labelKey: 'sev_warning',
    titleKey: 'sdm_title_warning',
    dotClass: 'bg-amber-400',
    tileActiveClass: 'bg-amber-950/90 border-amber-500 text-amber-300 font-bold',
    panelBorderClass: 'border-amber-500/60',
    badgeVariant: 'warning',
  },
  info: {
    key: 'info',
    labelKey: 'sev_info',
    titleKey: 'sdm_title_info',
    dotClass: 'bg-cyan-400',
    tileActiveClass: 'bg-cyan-950/90 border-cyan-500 text-cyan-300 font-bold',
    panelBorderClass: 'border-cyan-500/60',
    badgeVariant: 'info',
  },
  ignored: {
    key: 'ignored',
    labelKey: 'sev_ignored',
    titleKey: 'sdm_title_ignored',
    dotClass: 'bg-slate-400',
    tileActiveClass: 'bg-slate-900/90 border-slate-500 text-slate-300 font-bold',
    panelBorderClass: 'border-slate-500/60',
    badgeVariant: 'neutral',
  },
}

export const SEVERITY_TILE_ORDER = ['high', 'average', 'warning', 'info', 'ignored']
