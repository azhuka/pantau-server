<template>
  <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 font-mono">
    <!-- 1. Avg Host CPU -->
    <div class="noc-panel p-3 px-4 rounded-lg space-y-2">
      <div class="flex items-center justify-between gap-2 text-[11px] text-noc-muted uppercase font-bold">
        <span class="shrink-0">Avg Host CPU</span>
        <button
          v-if="peakCpu"
          type="button"
          @click="$emit('inspect-node', peakCpu.id)"
          class="text-cyan-300 hover:underline cursor-pointer normal-case font-semibold inline-flex items-center min-w-0 text-left"
          :title="`Peak CPU: ${peakCpu.hostname} (${peakCpu.val}%)`"
        >
          <span class="truncate">Peak: {{ peakCpu.hostname }}</span>
          <span class="shrink-0 ml-1">({{ peakCpu.val }}%)</span>
        </button>
      </div>
      <div class="flex items-baseline justify-between gap-2">
        <span class="text-xl font-black" :class="metricTextClass(avgCpu)">{{ avgCpu !== null ? `${avgCpu}%` : '-' }}</span>
        <span class="text-[11px] text-noc-muted">{{ onlineServers.length }} online</span>
      </div>
      <div class="w-full h-1.5 rounded-full bg-noc-void overflow-hidden">
        <div class="h-full rounded-full transition-all duration-300" :class="metricBarClass(avgCpu)" :style="{ width: `${Math.min(100, avgCpu || 0)}%` }"></div>
      </div>
    </div>

    <!-- 2. Avg Host Memory -->
    <div class="noc-panel p-3 px-4 rounded-lg space-y-2">
      <div class="flex items-center justify-between gap-2 text-[11px] text-noc-muted uppercase font-bold">
        <span class="shrink-0">Avg Host Memory</span>
        <button
          v-if="peakMem"
          type="button"
          @click="$emit('inspect-node', peakMem.id)"
          class="text-cyan-300 hover:underline cursor-pointer normal-case font-semibold inline-flex items-center min-w-0 text-left"
          :title="`Peak Memory: ${peakMem.hostname} (${peakMem.val}%)`"
        >
          <span class="truncate">Peak: {{ peakMem.hostname }}</span>
          <span class="shrink-0 ml-1">({{ peakMem.val }}%)</span>
        </button>
      </div>
      <div class="flex items-baseline justify-between gap-2">
        <span class="text-xl font-black" :class="metricTextClass(avgMem)">{{ avgMem !== null ? `${avgMem}%` : '-' }}</span>
        <span class="text-[11px] text-noc-muted">{{ onlineServers.length }} online</span>
      </div>
      <div class="w-full h-1.5 rounded-full bg-noc-void overflow-hidden">
        <div class="h-full rounded-full transition-all duration-300" :class="metricBarClass(avgMem)" :style="{ width: `${Math.min(100, avgMem || 0)}%` }"></div>
      </div>
    </div>

    <!-- 3. Avg Host Storage -->
    <div class="noc-panel p-3 px-4 rounded-lg space-y-2">
      <div class="flex items-center justify-between gap-2 text-[11px] text-noc-muted uppercase font-bold">
        <span class="shrink-0">Avg Host Storage</span>
        <button
          v-if="peakDisk"
          type="button"
          @click="$emit('inspect-node', peakDisk.id)"
          class="text-cyan-300 hover:underline cursor-pointer normal-case font-semibold inline-flex items-center min-w-0 text-left"
          :title="`Peak Storage: ${peakDisk.hostname} (${peakDisk.val}%)`"
        >
          <span class="truncate">Peak: {{ peakDisk.hostname }}</span>
          <span class="shrink-0 ml-1">({{ peakDisk.val }}%)</span>
        </button>
      </div>
      <div class="flex items-baseline justify-between gap-2">
        <span class="text-xl font-black" :class="metricTextClass(avgDisk)">{{ avgDisk !== null ? `${avgDisk}%` : '-' }}</span>
        <span class="text-[11px] text-noc-muted">{{ onlineServers.length }} online</span>
      </div>
      <div class="w-full h-1.5 rounded-full bg-noc-void overflow-hidden">
        <div class="h-full rounded-full transition-all duration-300" :class="metricBarClass(avgDisk)" :style="{ width: `${Math.min(100, avgDisk || 0)}%` }"></div>
      </div>
    </div>

    <!-- 4. Endpoints 24h SLA & Latency -->
    <button
      type="button"
      class="noc-panel p-3 px-4 rounded-lg space-y-2 cursor-pointer hover:border-noc-border-strong transition-colors text-left w-full"
      @click="openEndpoints"
      title="Open Asset Inventory -> Endpoints"
    >
      <div class="flex items-center justify-between text-[11px] text-noc-muted uppercase font-bold">
        <span>Endpoints 24h SLA</span>
        <span class="text-noc-sub font-semibold normal-case">
          {{ endpointSummary.avg_latency_ms !== null && endpointSummary.avg_latency_ms !== undefined ? `${endpointSummary.avg_latency_ms} ms avg` : 'No checks' }}
        </span>
      </div>
      <div class="flex items-baseline justify-between gap-2">
        <span class="text-xl font-black text-sky-300">
          {{ endpointSummary.avg_uptime_24h !== null && endpointSummary.avg_uptime_24h !== undefined ? `${endpointSummary.avg_uptime_24h}%` : '-' }}
        </span>
        <span class="text-[11px]" :class="networkSummary.degraded > 0 || networkSummary.down > 0 ? 'text-amber-300' : 'text-noc-muted'">
          Net: {{ networkSummary.up || 0 }}/{{ networkSummary.total || 0 }} UP
        </span>
      </div>
      <div class="w-full h-1.5 rounded-full bg-noc-void overflow-hidden">
        <div class="h-full rounded-full bg-sky-400 transition-all duration-300" :style="{ width: `${Math.min(100, endpointSummary.avg_uptime_24h || 0)}%` }"></div>
      </div>
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useControlPlaneStore } from '../../stores/controlPlane'

const props = defineProps({
  servers: { type: Array, default: () => [] },
  endpointSummary: { type: Object, default: () => ({ total: 0, up: 0, down: 0, avg_latency_ms: null, avg_uptime_24h: null }) },
  networkSummary: { type: Object, default: () => ({ total: 0, up: 0, degraded: 0, down: 0 }) },
})

const emit = defineEmits(['inspect-node', 'nav'])
const store = useControlPlaneStore()

const onlineServers = computed(() => (props.servers || []).filter(s => s.is_online))

function calcAvg(key) {
  const vals = onlineServers.value
    .map(s => (s[key] === null || s[key] === undefined || s[key] === '') ? NaN : Number(s[key]))
    .filter(v => Number.isFinite(v))
  if (!vals.length) return null
  return Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10
}

function calcPeak(key) {
  let best = null
  for (const s of onlineServers.value) {
    if (s[key] === null || s[key] === undefined || s[key] === '') continue
    const val = Number(s[key])
    if (!Number.isFinite(val)) continue
    if (!best || val > best.val) best = { id: s.id, hostname: s.hostname, val: Math.round(val * 10) / 10 }
  }
  return best
}

const avgCpu = computed(() => calcAvg('cpu'))
const avgMem = computed(() => calcAvg('mem_pct'))
const avgDisk = computed(() => calcAvg('disk_pct'))
const peakCpu = computed(() => calcPeak('cpu'))
const peakMem = computed(() => calcPeak('mem_pct'))
const peakDisk = computed(() => calcPeak('disk_pct'))

function metricTextClass(val) {
  if (val === null) return 'text-noc-muted'
  if (val >= 90) return 'text-rose-400'
  if (val >= 75) return 'text-amber-400'
  return 'text-noc-text'
}

function metricBarClass(val) {
  if (val === null) return 'bg-slate-600'
  if (val >= 90) return 'bg-rose-500'
  if (val >= 75) return 'bg-amber-400'
  return 'bg-cyan-400'
}

function openEndpoints() {
  store.requestedAssetCategory = 'endpoints'
  emit('nav', 'assets')
}
</script>
