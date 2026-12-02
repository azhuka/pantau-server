<template>
  <div class="hud-tactical-card rounded-xl p-4 font-mono space-y-3">
    <span class="hud-corner-tr"></span>
    <span class="hud-corner-bl"></span>

    <div class="flex items-center justify-between flex-wrap gap-2 border-b border-cyan-500/20 pb-2.5">
      <div class="flex items-center gap-2.5">
        <svg class="w-4 h-4 text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
        </svg>
        <div>
          <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Performance Metric History</h3>
          <p class="text-[10px] text-gray-400">Historical telemetry trends with interactive series &amp; min/avg/max analytics</p>
        </div>
        <span v-if="loading" class="inline-flex items-center gap-1.5 text-[11px] text-cyan-300 ml-1">
          <svg class="w-3 h-3 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
          </svg>
          <span>Loading...</span>
        </span>
      </div>
      <div class="inline-flex items-center bg-noc-void border border-cyan-900/50 rounded p-0.5 gap-0.5">
        <button
          v-for="r in PERF_RANGES"
          :key="r.id"
          type="button"
          @click="selectedRange = r.id"
          class="px-2.5 py-1 rounded text-[11px] font-bold transition cursor-pointer"
          :class="selectedRange === r.id
            ? 'bg-cyan-950 text-cyan-300 border border-cyan-500/60'
            : 'text-gray-400 hover:text-gray-200 border border-transparent'"
        >
          {{ r.label }}
        </button>
      </div>
    </div>

    <div v-if="loading && points.length === 0" class="text-xs text-gray-400 py-10 text-center">
      Loading telemetry history...
    </div>
    <div v-else-if="points.length < 2" class="text-xs text-gray-500 py-10 text-center">
      Not enough telemetry snapshots collected for this time range yet.
    </div>
    <div v-else class="space-y-3" :class="loading ? 'opacity-65 transition-opacity' : ''">
      <!-- 2x2 Symmetrical Grid: CPU, Memory, Disk, Load Average -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <NocChartCard
          title="CPU Usage"
          :capacity="cpuCapacity"
          :points="points"
          :series="cpuSeries"
          unit="%"
          :fixed-max="100"
        />
        <NocChartCard
          title="Memory Usage"
          :capacity="memCapacity"
          :points="points"
          :series="memSeries"
          unit="%"
          :fixed-max="100"
        />
        <NocChartCard
          title="Disk Usage"
          :capacity="diskCapacity"
          :points="points"
          :series="diskSeries"
          unit="%"
          :fixed-max="100"
          :show-legend="true"
        />
        <NocChartCard
          title="Load Average"
          :capacity="cpuCapacity"
          :points="points"
          :series="loadSeries"
          unit=""
          :fixed-max="null"
          :show-legend="true"
        />
      </div>

      <!-- Full-Width Network Throughput Card with Interface Selector -->
      <NocChartCard
        title="Network Throughput (RX / TX)"
        :points="points"
        :series="netSeries"
        unit="rate"
        :fixed-max="null"
        :wide="true"
        :show-legend="true"
      >
        <template #header-right>
          <div class="flex items-center gap-1.5 text-[11px]">
            <label for="perf-net-iface" class="text-gray-400">Interface:</label>
            <select
              id="perf-net-iface"
              v-model="selectedIface"
              class="bg-noc-surface border border-cyan-900/60 focus:border-cyan-400 rounded px-2 py-0.5 text-[11px] text-gray-200 outline-none cursor-pointer"
            >
              <option value="all">All Interfaces (Total)</option>
              <option v-for="ifc in netIfaces" :key="ifc" :value="ifc">{{ ifc }}</option>
            </select>
          </div>
        </template>
      </NocChartCard>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { usePerfCharts, PERF_RANGES, DISK_SERIES_COLORS } from '../../../utils/usePerfCharts'
import NocChartCard from './NocChartCard.vue'

const props = defineProps({
  serverId: { type: [Number, String], default: null },
  server: { type: Object, default: null },
})

const { selectedRange, selectedIface, points, diskMounts, netIfaces, loading } = usePerfCharts(props)

const cpuCapacity = computed(() => {
  const c = props.server?.hardware?.cpu?.cores || props.server?.hardware_specs?.cpu?.cores || props.server?.cpu_cores
  return c ? `${c} CPU` : ''
})

const memCapacity = computed(() => {
  const tot = props.server?.metrics?.mem_total
  if (!tot) return ''
  return `${(tot / (1024 * 1024 * 1024)).toFixed(1)} GB`
})

const diskCapacity = computed(() => {
  const n = diskMounts.value.length || props.server?.metrics?.disks?.length || 0
  return n > 0 ? `${n} ${n === 1 ? 'Mount' : 'Mounts'}` : ''
})

const cpuSeries = [
  { id: 'cpu', name: 'CPU', color: '#38bdf8', getValue: (p) => p?.cpu ?? null },
]

const memSeries = [
  { id: 'mem', name: 'RAM', color: '#f97316', getValue: (p) => p?.mem_pct ?? null },
]

const diskSeries = computed(() => {
  const diskList = props.server?.metrics?.disks || []
  if (diskMounts.value.length > 0) {
    return diskMounts.value.slice(0, 6).map((mount, idx) => {
      const matched = diskList.find((d) => (d.mount || d.mounted_on) === mount)
      const totBytes = matched?.total_bytes || matched?.total || 0
      const sizeLabel = totBytes > 0 ? ` (${Math.round(totBytes / (1024 * 1024 * 1024))} GB)` : ''
      return {
        id: `disk-${mount}`,
        name: `${mount}${sizeLabel}`,
        color: DISK_SERIES_COLORS[idx % DISK_SERIES_COLORS.length],
        getValue: (p) => p?.disks?.[mount] ?? (idx === 0 ? p?.disk ?? null : null),
      }
    })
  }
  return [{ id: 'disk', name: 'Max Disk', color: '#f59e0b', getValue: (p) => p?.disk ?? null }]
})

const loadSeries = [
  { id: 'load1', name: '1m', color: '#a855f7', getValue: (p) => p?.load1 ?? null },
  { id: 'load5', name: '5m', color: '#f43f5e', getValue: (p) => p?.load5 ?? null },
  { id: 'load15', name: '15m', color: '#38bdf8', getValue: (p) => p?.load15 ?? null },
]

const netSeries = computed(() => [
  {
    id: 'rx',
    name: 'Download (RX)',
    color: '#38bdf8',
    getValue: (p) => (selectedIface.value === 'all' ? (p?.net_rx ?? 0) : (p?.net_ifaces?.[selectedIface.value]?.[0] ?? 0)),
  },
  {
    id: 'tx',
    name: 'Upload (TX)',
    color: '#10b981',
    getValue: (p) => (selectedIface.value === 'all' ? (p?.net_tx ?? 0) : (p?.net_ifaces?.[selectedIface.value]?.[1] ?? 0)),
  },
])
</script>
