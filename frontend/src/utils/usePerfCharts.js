import { ref, watch } from 'vue'
import { apiFetch } from './api'

export const PERF_RANGES = [
  { id: 'today', label: 'Today' },
  { id: '1h', label: '1h' },
  { id: '6h', label: '6h' },
  { id: '24h', label: '24h' },
  { id: '7d', label: '7d' },
  { id: '30d', label: '30d' },
]

export const DISK_SERIES_COLORS = ['#f59e0b', '#38bdf8', '#10b981', '#a855f7', '#f43f5e', '#06b6d4']

/**
 * Catmull-Rom cubic spline generator for smooth NOC time-series curves.
 */
export function buildSmoothSpline(ptsList, minY = -Infinity, maxY = Infinity) {
  if (!ptsList || ptsList.length === 0) return ''
  if (ptsList.length === 1) return `M ${ptsList[0].x.toFixed(1)} ${ptsList[0].y.toFixed(1)}`
  if (ptsList.length === 2) {
    return `M ${ptsList[0].x.toFixed(1)} ${ptsList[0].y.toFixed(1)} L ${ptsList[1].x.toFixed(1)} ${ptsList[1].y.toFixed(1)}`
  }
  const clampY = (y) => Math.max(minY, Math.min(maxY, y))
  let d = `M ${ptsList[0].x.toFixed(1)} ${ptsList[0].y.toFixed(1)}`
  const n = ptsList.length
  const tension = 0.2
  for (let i = 0; i < n - 1; i++) {
    const p0 = i > 0 ? ptsList[i - 1] : ptsList[i]
    const p1 = ptsList[i]
    const p2 = ptsList[i + 1]
    const p3 = i < n - 2 ? ptsList[i + 2] : p2
    const cp1x = p1.x + (p2.x - p0.x) * tension
    const cp1y = clampY(p1.y + (p2.y - p0.y) * tension)
    const cp2x = p2.x - (p3.x - p1.x) * tension
    const cp2y = clampY(p2.y - (p3.y - p1.y) * tension)
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`
  }
  return d
}

/**
 * Compute clean Y-axis scale and 4-5 tick values for dynamic metrics (Load / Rate).
 */
export function computeNiceScale(maxVal, unit) {
  if (unit === 'rate') {
    const rawMax = Math.max(maxVal * 1.15, 1024)
    const exp = Math.pow(2, Math.floor(Math.log2(rawMax)))
    const step = rawMax / exp <= 1.5 ? exp / 4 : exp / 2
    const yMax = Math.ceil(rawMax / step) * step
    return { yMax, yTicks: [0, yMax * 0.25, yMax * 0.5, yMax * 0.75, yMax] }
  }
  if (unit === 'ms') {
    if (maxVal <= 4) return { yMax: 4, yTicks: [0, 1, 2, 3, 4] }
    const rough = Math.ceil(maxVal * 1.15)
    const step = Math.max(1, Math.ceil(rough / 4))
    const yMax = step * 4
    return { yMax, yTicks: [0, step, step * 2, step * 3, yMax] }
  }
  if (maxVal <= 0.05) return { yMax: 1.0, yTicks: [0, 0.5, 1.0] }
  if (maxVal <= 2.2) return { yMax: 3.0, yTicks: [0, 1.0, 2.0, 3.0] }
  const rough = Math.ceil(maxVal * 1.15)
  const step = Math.max(1, Math.ceil(rough / 4))
  const yMax = step * 4
  return { yMax, yTicks: [0, step, step * 2, step * 3, yMax] }
}

/**
 * Format chart values consistently for axis ticks, legends, and tooltips.
 */
export function formatChartVal(v, unit, compact = false) {
  if (v == null || Number.isNaN(v)) return '-'
  const num = Number(v)
  if (unit === '%') return compact ? `${Math.round(num)}%` : `${num.toFixed(1)}%`
  if (unit === 'ms') return `${Math.round(num)} ms`
  if (unit === 'rate') {
    if (num < 1024) return `${num.toFixed(0)} B/s`
    if (num < 1024 * 1024) return `${(num / 1024).toFixed(compact ? 0 : 1)} KB/s`
    return `${(num / (1024 * 1024)).toFixed(compact ? 1 : 2)} MB/s`
  }
  return num.toFixed(compact && num >= 10 ? 0 : 2)
}

export function fmtChartFullTime(epochSec) {
  if (!epochSec) return '-'
  const d = new Date(epochSec * 1000)
  return d.toLocaleDateString([], { day: '2-digit', month: 'short' }) + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

export function findNearestPointIndex(points, targetT) {
  let bestIdx = 0
  let bestDiff = Infinity
  for (let i = 0; i < points.length; i++) {
    const diff = Math.abs(points[i].t - targetT)
    if (diff < bestDiff) {
      bestDiff = diff
      bestIdx = i
    }
  }
  return bestIdx
}

export function buildChartXTicks(points, t0, t1, xOf) {
  const n = points.length
  if (n < 2) return []
  const count = Math.min(5, n)
  const span = t1 - t0
  const out = []
  for (let i = 0; i < count; i++) {
    const idx = i === count - 1 ? n - 1 : Math.round((i / (count - 1)) * (n - 1))
    const t = points[idx].t
    const d = new Date(t * 1000)
    const label = span > 48 * 3600
      ? d.toLocaleDateString([], { day: '2-digit', month: 'short' })
      : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
    out.push({ idx, x: xOf(t), label, anchor: i === 0 ? 'start' : (i === count - 1 ? 'end' : 'middle') })
  }
  return out
}

/**
 * Manages performance metric history fetching for a server workspace.
 */
export function usePerfCharts(props) {
  const selectedRange = ref('24h')
  const selectedIface = ref('all')
  const points = ref([])
  const diskMounts = ref([])
  const netIfaces = ref([])
  const loading = ref(false)
  let abortCtrl = null

  async function fetchPerf() {
    if (!props.serverId) return
    if (abortCtrl) abortCtrl.abort()
    abortCtrl = new AbortController()
    loading.value = true
    try {
      const res = await apiFetch(`/api/servers/${props.serverId}/perf?range=${selectedRange.value}`, {
        signal: abortCtrl.signal,
      })
      if (res.ok) {
        const data = await res.json()
        points.value = data.points || []
        diskMounts.value = data.disk_mounts || []
        netIfaces.value = data.net_ifaces || []
        if (selectedIface.value !== 'all' && !netIfaces.value.includes(selectedIface.value)) {
          selectedIface.value = 'all'
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        points.value = []
        diskMounts.value = []
        netIfaces.value = []
      }
    } finally {
      loading.value = false
    }
  }

  watch(() => [props.serverId, selectedRange.value], () => {
    fetchPerf()
  }, { immediate: true })

  return {
    selectedRange,
    selectedIface,
    points,
    diskMounts,
    netIfaces,
    loading,
  }
}
