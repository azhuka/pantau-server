<script setup>
import { apiFetch } from '../../../utils/api'
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { formatBytes, formatUptime, getBarFillClass, isServerOnline, parseUtcDate } from '../../../utils/formatters'
import { useThresholds } from '../../../utils/useThresholds'

const { thresholds, loadThresholds } = useThresholds()
onMounted(() => { loadThresholds() })

const props = defineProps({
  server: { type: Object, default: () => ({}) },
  processesCount: { type: Number, default: 0 },
})

const isOnline = computed(() => isServerOnline(props.server))
const lastSeenTitle = computed(() => {
  const ls = props.server?.last_seen
  if (!ls) return 'Host offline: showing last recorded snapshot'
  return `Host offline since ${parseUtcDate(ls).toLocaleString()} (showing last snapshot)`
})

const recentPts = ref([])
const hoverIdx = ref(null)
let trendAbortCtrl = null
let trendSeq = 0

function onSparkHover(ev) {
  const n = recentPts.value.length
  if (n < 2) return
  const rect = ev.currentTarget.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / Math.max(1, rect.width)))
  hoverIdx.value = Math.round(ratio * (n - 1))
}

async function fetchRecentTrend(sid) {
  if (!sid) return
  if (trendAbortCtrl) trendAbortCtrl.abort()
  trendAbortCtrl = new AbortController()
  const { signal } = trendAbortCtrl
  const seq = ++trendSeq
  recentPts.value = []
  hoverIdx.value = null
  try {
    const res = await apiFetch(`/api/servers/${sid}/perf?range=1h`, { signal })
    if (res.ok) {
      const data = await res.json()
      if (seq === trendSeq && !signal.aborted) {
        recentPts.value = (data.points || []).slice(-24)
      }
    }
  } catch (err) {
    if (err?.name !== 'AbortError') recentPts.value = []
  }
}

watch(() => props.server?.id, (sid) => {
  if (sid) fetchRecentTrend(sid)
}, { immediate: true })
onUnmounted(() => { if (trendAbortCtrl) trendAbortCtrl.abort() })

function buildSparkCoords(key) {
  const pts = recentPts.value
  if (pts.length < 2) return []
  const vals = pts.map((p) => Number(p?.[key] ?? 0))
  const minV = Math.min(...vals)
  const maxV = Math.max(...vals)
  const pad = Math.max((maxV - minV) * 0.2, 2)
  const lo = Math.max(0, minV - pad)
  const hi = Math.min(100, maxV + pad)
  const span = Math.max(hi - lo, 1)
  return vals.map((v, i) => ({
    x: (i / (vals.length - 1)) * 300,
    y: 34 - ((v - lo) / span) * 28 - 3,
  }))
}

const cpuCoords = computed(() => buildSparkCoords('cpu'))
const ramCoords = computed(() => buildSparkCoords('mem_pct'))
const toLine = (coords) => coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ')
const toArea = (coords) => (coords.length < 2 ? '' : `M0,34 L${coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' L')} L300,34 Z`)

const ramPct = computed(() => {
  const tot = props.server?.metrics?.mem_total || 0
  const used = props.server?.metrics?.mem_used || 0
  return tot > 0 ? Math.min((used / tot) * 100, 100) : 0
})
const swapPct = computed(() => {
  const tot = props.server?.metrics?.swap_total || 0
  const used = props.server?.metrics?.swap_used || 0
  return tot > 0 ? Math.min((used / tot) * 100, 100) : 0
})
</script>

<template>
  <div class="lg:col-span-7 noc-panel rounded-xl p-3 flex flex-col justify-between gap-2.5">

    <div class="flex items-center justify-between border-b border-cyan-500/15 pb-1.5">
      <div class="flex items-center gap-1.5">
        <svg class="w-3.5 h-3.5 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
        <h3 class="text-[11px] font-bold text-cyan-400 uppercase tracking-wider">Resource &amp; Load</h3>
      </div>
      <span v-if="isOnline" class="inline-flex items-center gap-1.5 text-[10px] text-emerald-400 font-semibold">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>LIVE
      </span>
      <span v-else class="inline-flex items-center gap-1.5 text-[10px] text-amber-400 font-semibold" :title="lastSeenTitle">
        <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>LAST SNAPSHOT
      </span>
    </div>

    <!-- 6 Compact Chips -->
    <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
      <!-- CPU -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5">
        <div class="flex items-center justify-between gap-1">
          <span class="text-[10px] text-gray-400 font-bold uppercase">CPU</span>
          <span class="text-xs font-black text-gray-100">{{ (server?.metrics?.cpu || 0).toFixed(1) }}%</span>
        </div>
        <div class="cyber-bar-track mt-1.5">
          <div :class="getBarFillClass(server?.metrics?.cpu, 'cyber-bar-fill-cyan', thresholds.cpu_warn, thresholds.cpu_average)" :style="{ width: `${Math.min(server?.metrics?.cpu || 0, 100)}%` }"></div>
        </div>
      </div>

      <!-- Load Avg -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5 flex flex-col justify-between">
        <div class="flex items-center justify-between gap-1">
          <span class="text-[10px] text-gray-400 font-bold uppercase">Load (1/5/15m)</span>
        </div>
        <div class="text-[11px] font-bold text-cyan-300 truncate mt-0.5">{{ (server?.metrics?.load || [0, 0, 0]).map(v => Number(v).toFixed(2)).join(' · ') }}</div>
      </div>

      <!-- RAM -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5" :title="`${formatBytes(server?.metrics?.mem_used)} / ${formatBytes(server?.metrics?.mem_total)}`">
        <div class="flex items-center justify-between gap-1">
          <span class="text-[10px] text-gray-400 font-bold uppercase">RAM</span>
          <span class="text-[11px] font-bold text-gray-100 truncate">{{ formatBytes(server?.metrics?.mem_used) }} <span class="text-[10px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.mem_total) }}</span></span>
        </div>
        <div class="cyber-bar-track mt-1.5">
          <div :class="getBarFillClass(ramPct, 'cyber-bar-fill-emerald', thresholds.ram_warn, thresholds.ram_average)" :style="{ width: `${ramPct}%` }"></div>
        </div>
      </div>

      <!-- Swap -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5" :title="`${formatBytes(server?.metrics?.swap_used)} / ${formatBytes(server?.metrics?.swap_total)}`">
        <div class="flex items-center justify-between gap-1">
          <span class="text-[10px] text-gray-400 font-bold uppercase">Swap</span>
          <span class="text-[11px] font-bold text-gray-100 truncate">{{ formatBytes(server?.metrics?.swap_used) }} <span class="text-[10px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.swap_total) }}</span></span>
        </div>
        <div class="cyber-bar-track mt-1.5">
          <div :class="getBarFillClass(swapPct, 'cyber-bar-fill-cyan', thresholds.swap_warn, thresholds.swap_average)" :style="{ width: `${swapPct}%` }"></div>
        </div>
      </div>

      <!-- Processes -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5 flex items-center justify-between gap-1">
        <span class="text-[10px] text-gray-400 font-bold uppercase">Processes</span>
        <span class="text-xs font-black text-gray-100">{{ server?.metrics?.procs || processesCount || 0 }}</span>
      </div>

      <!-- Uptime -->
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5 flex items-center justify-between gap-1">
        <span class="text-[10px] text-gray-400 font-bold uppercase">Uptime</span>
        <span class="text-[11px] font-bold text-emerald-400 truncate">{{ formatUptime(server?.metrics?.uptime_secs) }}</span>
      </div>
    </div>

    <!-- Compact 10-Min Interactive Sparklines -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5">
        <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase mb-1">
          <span>CPU Trend (10m)</span>
          <span class="text-cyan-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].cpu || 0).toFixed(1)}%` : `${(server?.metrics?.cpu || 0).toFixed(1)}%` }}</span>
        </div>
        <div v-if="cpuCoords.length < 2" class="h-8 flex items-center justify-center text-[10px] text-gray-500 italic">
          {{ isOnline ? 'Collecting 10m samples...' : 'No recent trend (host offline)' }}
        </div>
        <svg v-else viewBox="0 0 300 34" preserveAspectRatio="none" class="w-full h-8 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
          <defs>
            <linearGradient id="spark-cpu-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28" />
              <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <path :d="toArea(cpuCoords)" fill="url(#spark-cpu-grad)" />
          <polyline :points="toLine(cpuCoords)" fill="none" stroke="#38bdf8" stroke-width="1.7" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
          <circle v-if="hoverIdx !== null && cpuCoords[hoverIdx]" :cx="cpuCoords[hoverIdx].x" :cy="cpuCoords[hoverIdx].y" r="3" fill="#38bdf8" stroke="#050811" stroke-width="1.2" />
        </svg>
      </div>
      <div class="bg-noc-void border border-cyan-900/40 rounded-md px-2.5 py-1.5">
        <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase mb-1">
          <span>RAM Trend (10m)</span>
          <span class="text-emerald-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].mem_pct || 0).toFixed(1)}%` : `${ramPct.toFixed(1)}%` }}</span>
        </div>
        <div v-if="ramCoords.length < 2" class="h-8 flex items-center justify-center text-[10px] text-gray-500 italic">
          {{ isOnline ? 'Collecting 10m samples...' : 'No recent trend (host offline)' }}
        </div>
        <svg v-else viewBox="0 0 300 34" preserveAspectRatio="none" class="w-full h-8 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
          <defs>
            <linearGradient id="spark-ram-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#34d399" stop-opacity="0.28" />
              <stop offset="100%" stop-color="#34d399" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <path :d="toArea(ramCoords)" fill="url(#spark-ram-grad)" />
          <polyline :points="toLine(ramCoords)" fill="none" stroke="#34d399" stroke-width="1.7" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
          <circle v-if="hoverIdx !== null && ramCoords[hoverIdx]" :cx="ramCoords[hoverIdx].x" :cy="ramCoords[hoverIdx].y" r="3" fill="#34d399" stroke="#050811" stroke-width="1.2" />
        </svg>
      </div>
    </div>
  </div>
</template>
