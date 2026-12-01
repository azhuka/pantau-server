<script setup>
import { ref, computed, watch } from 'vue'
import { formatBytes, formatUptime } from '../../../utils/formatters'

const props = defineProps({
  server: { type: Object, default: () => ({}) },
  processesCount: { type: Number, default: 0 },
})

const recentPts = ref([])
const hoverIdx = ref(null)

function onSparkHover(ev) {
  const n = recentPts.value.length
  if (n < 2) return
  const rect = ev.currentTarget.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / Math.max(1, rect.width)))
  hoverIdx.value = Math.round(ratio * (n - 1))
}

async function fetchRecentTrend(sid) {
  if (!sid) return
  try {
    const token = localStorage.getItem('pantau_token') || ''
    const res = await fetch(`/api/servers/${sid}/perf?range=1h`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (res.ok) {
      const data = await res.json()
      recentPts.value = (data.points || []).slice(-24)
    }
  } catch {}
}

watch(() => props.server?.id, (sid) => {
  if (sid) fetchRecentTrend(sid)
}, { immediate: true })

function buildSparkline(key) {
  const pts = recentPts.value
  if (pts.length < 2) return ''
  const vals = pts.map(p => Number(p?.[key] ?? 0))
  const maxV = Math.max(100, ...vals)
  return vals.map((v, i) => {
    const x = (i / (vals.length - 1)) * 300
    const y = 30 - (Math.min(v, maxV) / maxV) * 28
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

const cpuSparkline = computed(() => buildSparkline('cpu'))
const ramSparkline = computed(() => buildSparkline('mem_pct'))
const ramPctText = computed(() => {
  const tot = props.server?.metrics?.mem_total || 0
  const used = props.server?.metrics?.mem_used || 0
  return tot > 0 ? ((used / tot) * 100).toFixed(1) : '0.0'
})
</script>

<template>
  <div class="lg:col-span-8 space-y-2.5">
    <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
      <!-- CPU Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">CPU</div>
        <div class="text-lg font-black text-gray-100 mt-0.5">{{ (server?.metrics?.cpu || 0).toFixed(1) }}%</div>
        <div class="cyber-bar-track mt-1">
          <div :class="(server?.metrics?.cpu || 0) > 80 ? 'cyber-bar-fill-crimson' : (server?.metrics?.cpu || 0) > 60 ? 'cyber-bar-fill-amber' : 'cyber-bar-fill-cyan'" :style="{ width: `${Math.min(server?.metrics?.cpu || 0, 100)}%` }"></div>
        </div>
      </div>

      <!-- Load Avg Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">LOAD AVG</div>
        <div class="text-xs font-bold text-cyan-300 mt-1 truncate">{{ (server?.metrics?.load || [0, 0, 0]).map(v => Number(v).toFixed(2)).join(' · ') }}</div>
        <div class="text-[10px] text-gray-500 mt-1">1 / 5 / 15m</div>
      </div>

      <!-- RAM Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">RAM</div>
        <div class="text-sm font-black text-gray-100 mt-0.5 truncate" :title="`${formatBytes(server?.metrics?.mem_used)} / ${formatBytes(server?.metrics?.mem_total)}`">
          {{ formatBytes(server?.metrics?.mem_used) }} <span class="text-[11px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.mem_total) }}</span>
        </div>
        <div class="cyber-bar-track mt-1.5">
          <div class="cyber-bar-fill-emerald" :style="{ width: `${Math.min(((server?.metrics?.mem_used || 0) / (server?.metrics?.mem_total || 1)) * 100, 100)}%` }"></div>
        </div>
      </div>

      <!-- Swap Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">SWAP</div>
        <div class="text-sm font-black text-gray-100 mt-0.5 truncate" :title="`${formatBytes(server?.metrics?.swap_used)} / ${formatBytes(server?.metrics?.swap_total)}`">
          {{ formatBytes(server?.metrics?.swap_used) }} <span class="text-[11px] font-normal text-gray-400">/ {{ formatBytes(server?.metrics?.swap_total) }}</span>
        </div>
        <div class="cyber-bar-track mt-1.5">
          <div class="cyber-bar-fill-cyan" :style="{ width: `${Math.min(((server?.metrics?.swap_used || 0) / (server?.metrics?.swap_total || 1)) * 100, 100)}%` }"></div>
        </div>
      </div>

      <!-- Processes Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">PROCESSES</div>
        <div class="text-lg font-black text-gray-100 mt-0.5">{{ server?.metrics?.procs || processesCount || 0 }}</div>
        <div class="text-[10px] text-gray-500 mt-0.5">tasks running</div>
      </div>

      <!-- Uptime Chip -->
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="text-[10px] text-gray-400 font-bold uppercase tracking-wider">UPTIME</div>
        <div class="text-xs font-bold text-emerald-400 mt-1 truncate">{{ formatUptime(server?.metrics?.uptime_secs) }}</div>
        <div class="text-[10px] text-gray-500 mt-1 truncate">{{ server?.os_label || 'Linux' }}</div>
      </div>
    </div>

    <!-- 10-Min Interactive Sparklines (CPU & RAM) -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase tracking-wider mb-1">
          <span>CPU Trend (10m)</span>
          <span class="text-cyan-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].cpu || 0).toFixed(1)}%` : `${(server?.metrics?.cpu || 0).toFixed(1)}%` }}</span>
        </div>
        <svg viewBox="0 0 300 30" preserveAspectRatio="none" class="w-full h-7 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
          <polyline v-if="cpuSparkline" :points="cpuSparkline" fill="none" stroke="#38bdf8" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        </svg>
      </div>
      <div class="hud-tactical-card p-2.5 rounded-lg">
        <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold uppercase tracking-wider mb-1">
          <span>RAM Trend (10m)</span>
          <span class="text-emerald-300">{{ hoverIdx !== null && recentPts[hoverIdx] ? `${Number(recentPts[hoverIdx].ram || 0).toFixed(1)}%` : `${ramPctText}%` }}</span>
        </div>
        <svg viewBox="0 0 300 30" preserveAspectRatio="none" class="w-full h-7 overflow-visible cursor-crosshair" @mousemove="onSparkHover($event)" @mouseleave="hoverIdx = null">
          <polyline v-if="ramSparkline" :points="ramSparkline" fill="none" stroke="#34d399" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        </svg>
      </div>
    </div>
  </div>
</template>
