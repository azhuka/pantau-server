import { ref, watch } from 'vue'

export const PERF_RANGES = [
  { id: '1h', label: '1h' },
  { id: '6h', label: '6h' },
  { id: '24h', label: '24h' },
  { id: 'today', label: 'Today' },
  { id: '7d', label: '7d' },
  { id: '30d', label: '30d' },
]

export const PERF_CHARTS = [
  { key: 'cpu', title: 'CPU Usage (%)', unit: '%', color: '#38bdf8', fixedMax: 100 },
  { key: 'mem_pct', title: 'Memory Usage (%)', unit: '%', color: '#10b981', fixedMax: 100 },
  { key: 'disk', title: 'Disk Usage (%)', unit: '%', color: '#f59e0b', fixedMax: 100 },
  { key: 'load1', title: 'Load Average (1m)', unit: '', color: '#a855f7', fixedMax: null },
]

/**
 * Manages performance metric history fetching, SVG path math, and hover tooltips.
 */
export function usePerfCharts(props) {
  const selectedRange = ref('24h')
  const points = ref([])
  const loading = ref(false)
  const hoveredIdx = ref(null)
  let abortCtrl = null

  async function fetchPerf() {
    if (!props.serverId) return
    if (abortCtrl) abortCtrl.abort()
    abortCtrl = new AbortController()
    loading.value = true
    try {
      const token = localStorage.getItem('pantau_token') || ''
      const res = await fetch(`/api/servers/${props.serverId}/perf?range=${selectedRange.value}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: abortCtrl.signal,
      })
      if (res.ok) {
        const data = await res.json()
        points.value = data.points || []
      }
    } catch (err) {
      if (err.name !== 'AbortError') points.value = []
    } finally {
      loading.value = false
    }
  }

  watch(() => [props.serverId, selectedRange.value], () => {
    hoveredIdx.value = null
    fetchPerf()
  }, { immediate: true })

  function latestVal(key) {
    for (let i = points.value.length - 1; i >= 0; i--) {
      if (points.value[i]?.[key] != null) return points.value[i][key]
    }
    return null
  }

  function maxFor(key, fixedMax) {
    if (fixedMax) return fixedMax
    let max = 0
    for (const p of points.value) {
      const v = Number(p?.[key] ?? 0)
      if (v > max) max = v
    }
    return Math.max(max * 1.15, 1)
  }

  function xAt(idx, width = 360) {
    const n = points.value.length
    if (n <= 1) return 0
    return (idx / (n - 1)) * width
  }

  function yAt(val, key, fixedMax, height = 84) {
    const m = maxFor(key, fixedMax)
    const clamped = Math.max(0, Math.min(Number(val ?? 0), m))
    return height - (clamped / m) * (height - 6) - 3
  }

  function buildLinePath(key, fixedMax, width = 360, height = 84) {
    let d = ''
    points.value.forEach((p, idx) => {
      if (p?.[key] == null) return
      const cmd = d ? 'L' : 'M'
      d += `${cmd}${xAt(idx, width).toFixed(1)},${yAt(p[key], key, fixedMax, height).toFixed(1)} `
    })
    return d.trim()
  }

  function buildAreaPath(key, fixedMax, width = 360, height = 84) {
    const line = buildLinePath(key, fixedMax, width, height)
    if (!line) return ''
    return `${line} L${width},${height} L0,${height} Z`
  }

  function onHover(ev) {
    const rect = ev.currentTarget.getBoundingClientRect()
    if (!rect.width || points.value.length < 2) return
    const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width))
    hoveredIdx.value = Math.round(ratio * (points.value.length - 1))
  }

  function formatVal(v, unit) {
    if (v == null) return '-'
    return unit === '%' ? `${Number(v).toFixed(1)}%` : Number(v).toFixed(2)
  }

  function formatBps(bps) {
    if (bps == null) return '-'
    const v = Number(bps)
    if (v < 1024) return `${v.toFixed(0)} B/s`
    if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB/s`
    return `${(v / (1024 * 1024)).toFixed(2)} MB/s`
  }

  function fmtTime(epochSec) {
    if (!epochSec) return ''
    return new Date(epochSec * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return {
    selectedRange, points, loading, hoveredIdx,
    latestVal, xAt, yAt, buildLinePath, buildAreaPath, onHover, formatVal, formatBps, fmtTime,
  }
}
