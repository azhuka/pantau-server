<template>
  <div class="grid grid-cols-1 lg:grid-cols-3 gap-3.5 mb-8">
    <!-- 1. Environment & Server Availability -->
    <div class="noc-panel rounded-lg p-4 flex flex-col justify-between">
      <div class="flex items-center justify-between border-b border-noc-border pb-2 mb-3">
        <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text">Environment &amp; Availability</h3>
        <button
          type="button"
          @click="goAssets('servers')"
          class="text-[11px] font-semibold text-noc-accent hover:underline cursor-pointer"
        >
          View Servers →
        </button>
      </div>

      <div class="space-y-2 text-xs font-mono">
        <div
          v-for="row in envBreakdown"
          :key="row.key"
          class="flex items-center justify-between py-1 px-2 rounded bg-noc-void/60 border border-noc-border/60"
        >
          <span class="text-noc-sub font-sans font-medium">{{ row.label }}</span>
          <div class="flex items-center gap-2">
            <span class="text-emerald-400 font-bold">{{ row.up }}</span>
            <span class="text-noc-muted">/</span>
            <span class="text-noc-text font-bold">{{ row.total }}</span>
            <span v-if="row.down > 0" class="text-[10px] px-1.5 py-0.2 rounded bg-rose-950/70 text-rose-300 border border-rose-700/50">{{ row.down }} down</span>
          </div>
        </div>
        <div class="flex items-center justify-between pt-1 text-[11px] text-noc-muted">
          <span>In Maintenance</span>
          <span class="font-bold text-amber-300">{{ maintCount }}</span>
        </div>
      </div>
    </div>

    <!-- 2. Resource & Service Posture -->
    <div class="noc-panel rounded-lg p-4 flex flex-col justify-between">
      <div class="flex items-center justify-between border-b border-noc-border pb-2 mb-3">
        <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text">Resource &amp; Service Posture</h3>
        <span class="text-[11px] font-mono text-noc-muted">{{ onlineServers.length }} online</span>
      </div>

      <div class="space-y-2.5 text-xs font-mono">
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-noc-muted">Avg CPU Load</span>
            <span class="font-bold text-noc-text">{{ avgCpu.toFixed(1) }}%</span>
          </div>
          <div class="cyber-bar-track"><div :class="getBarFillClass(avgCpu, 'cyber-bar-fill-cyan', thresholds.cpu_warn, thresholds.cpu_average)" :style="{ width: `${Math.min(avgCpu, 100)}%` }"></div></div>
        </div>
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-noc-muted">Avg Memory Usage</span>
            <span class="font-bold text-noc-text">{{ avgRam.toFixed(1) }}%</span>
          </div>
          <div class="cyber-bar-track"><div :class="getBarFillClass(avgRam, 'cyber-bar-fill-emerald', thresholds.ram_warn, thresholds.ram_average)" :style="{ width: `${Math.min(avgRam, 100)}%` }"></div></div>
        </div>
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-noc-muted">Avg Root Storage</span>
            <span class="font-bold text-noc-text">{{ avgDisk.toFixed(1) }}%</span>
          </div>
          <div class="cyber-bar-track"><div :class="getBarFillClass(avgDisk, 'cyber-bar-fill-cyan', thresholds.disk_warn, thresholds.disk_average)" :style="{ width: `${Math.min(avgDisk, 100)}%` }"></div></div>
        </div>

        <div class="pt-1.5 border-t border-noc-border/60 flex items-center justify-between text-[11px]">
          <span class="text-noc-muted">Monitored Services</span>
          <span class="font-bold">
            <span :class="servicesUp < servicesTotal ? 'text-amber-400' : 'text-emerald-400'">{{ servicesUp }}</span>
            <span class="text-noc-muted">/{{ servicesTotal }} up</span>
          </span>
        </div>
      </div>
    </div>

    <!-- 3. Endpoints & Network Posture -->
    <div class="noc-panel rounded-lg p-4 flex flex-col justify-between">
      <div class="flex items-center justify-between border-b border-noc-border pb-2 mb-3">
        <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text">Endpoints &amp; Network Devices</h3>
        <button
          type="button"
          @click="goAssets('endpoints')"
          class="text-[11px] font-semibold text-noc-accent hover:underline cursor-pointer"
        >
          View Inventory →
        </button>
      </div>

      <div class="space-y-2.5 text-xs font-mono">
        <div class="p-2.5 rounded bg-noc-void/60 border border-noc-border/60 space-y-1">
          <div class="flex items-center justify-between">
            <span class="font-sans font-semibold text-noc-sub">Endpoints (HTTP / ICMP / TCP)</span>
            <span class="font-bold text-noc-text">{{ endpointSummary.total || 0 }}</span>
          </div>
          <div class="flex items-center gap-3 text-[11px]">
            <span class="text-emerald-400">{{ endpointSummary.up || 0 }} UP</span>
            <span :class="(endpointSummary.degraded || 0) > 0 ? 'text-amber-400 font-bold' : 'text-noc-muted'">{{ endpointSummary.degraded || 0 }} Degraded</span>
            <span :class="(endpointSummary.down || 0) > 0 ? 'text-rose-400 font-bold' : 'text-noc-muted'">{{ endpointSummary.down || 0 }} Down</span>
          </div>
          <div class="text-[10px] text-noc-muted pt-0.5">
            Avg Latency: {{ endpointSummary.avg_latency_ms !== null && endpointSummary.avg_latency_ms !== undefined ? `${endpointSummary.avg_latency_ms} ms` : '-' }}
            · 24h Uptime: {{ endpointSummary.avg_uptime_24h !== null && endpointSummary.avg_uptime_24h !== undefined ? `${endpointSummary.avg_uptime_24h}%` : '-' }}
          </div>
        </div>

        <div class="p-2.5 rounded bg-noc-void/60 border border-noc-border/60 space-y-1">
          <div class="flex items-center justify-between">
            <span class="font-sans font-semibold text-noc-sub">Network Devices (SNMP)</span>
            <span class="font-bold text-noc-text">{{ networkSummary.total || 0 }}</span>
          </div>
          <div class="flex items-center gap-3 text-[11px]">
            <span class="text-emerald-400">{{ networkSummary.up || 0 }} UP</span>
            <span :class="(networkSummary.degraded || 0) > 0 ? 'text-amber-400 font-bold' : 'text-noc-muted'">{{ networkSummary.degraded || 0 }} Degraded</span>
            <span :class="(networkSummary.down || 0) > 0 ? 'text-rose-400 font-bold' : 'text-noc-muted'">{{ networkSummary.down || 0 }} Down</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useControlPlaneStore } from '../../stores/controlPlane'
import { getBarFillClass } from '../../utils/formatters'
import { useThresholds } from '../../utils/useThresholds'

const props = defineProps({
  servers: { type: Array, default: () => [] },
  endpointSummary: { type: Object, default: () => ({ total: 0, up: 0, down: 0, degraded: 0, avg_latency_ms: null, avg_uptime_24h: null }) },
  networkSummary: { type: Object, default: () => ({ total: 0, up: 0, degraded: 0, down: 0 }) },
})

const emit = defineEmits(['nav'])
const store = useControlPlaneStore()
const { thresholds, loadThresholds } = useThresholds()
onMounted(() => { loadThresholds() })

function goAssets(cat) {
  store.requestedAssetCategory = cat
  emit('nav', 'assets')
}

const envBreakdown = computed(() => {
  const defs = [
    { key: 'production_core', label: 'Production Core' },
    { key: 'production_standard', label: 'Production Standard' },
    { key: 'non_production', label: 'Non-Production' },
  ]
  return defs.map((d) => {
    const items = props.servers.filter((s) => (s.environment || 'production_core') === d.key)
    const up = items.filter((s) => s.is_online).length
    return { ...d, total: items.length, up, down: items.length - up }
  })
})

const maintCount = computed(() => props.servers.filter((s) => s.is_maintenance).length)
const onlineServers = computed(() => props.servers.filter((s) => s.is_online))

const avgCpu = computed(() => {
  if (!onlineServers.value.length) return 0
  return onlineServers.value.reduce((acc, s) => acc + Number(s.cpu || 0), 0) / onlineServers.value.length
})
const avgRam = computed(() => {
  if (!onlineServers.value.length) return 0
  return onlineServers.value.reduce((acc, s) => acc + Number(s.mem_pct || 0), 0) / onlineServers.value.length
})
const avgDisk = computed(() => {
  if (!onlineServers.value.length) return 0
  return onlineServers.value.reduce((acc, s) => acc + Number(s.disk_pct || 0), 0) / onlineServers.value.length
})

const servicesUp = computed(() => onlineServers.value.reduce((acc, s) => acc + Number(s.services_up || 0), 0))
const servicesTotal = computed(() => onlineServers.value.reduce((acc, s) => acc + Number(s.services_total || 0), 0))
</script>
