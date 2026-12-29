<template>
  <div class="space-y-4">
    <!-- KPI Strip -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5 font-mono">
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-cyan-400 cursor-help" title="Total routers, switches, or firewalls registered via SNMP">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Total Devices</div>
        <div class="text-xl font-black text-noc-text mt-0.5">{{ summary.total || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-emerald-400 cursor-help" title="Devices reachable and operating normally">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Healthy (UP)</div>
        <div class="text-xl font-black text-emerald-400 mt-0.5">{{ summary.up || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-amber-400 cursor-help" title="Device is reachable, but WAN link, ISP gateway, CPU, or bandwidth has an issue">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Degraded</div>
        <div class="text-xl font-black text-amber-400 mt-0.5">{{ summary.degraded || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-rose-500 cursor-help" title="Device is not responding to SNMP (check power, network, or SNMP settings)">
        <div class="text-[11px] text-noc-muted uppercase font-bold">Unreachable</div>
        <div class="text-xl font-black text-rose-400 mt-0.5">{{ summary.down || 0 }}</div>
      </div>
    </div>

    <!-- Split-Pane Master-Detail (LibreNMS / Uptime Kuma Style) -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start mb-8">
      <!-- Left Pane: Search, Filter & Device List -->
      <div class="lg:col-span-5 noc-panel rounded-xl p-3 space-y-3">
        <div class="flex items-center justify-between border-b border-noc-border pb-2">
          <h3 class="text-xs font-bold uppercase tracking-wider text-noc-text flex items-center gap-2">
            <svg class="w-3.5 h-3.5 text-noc-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/>
              <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
            </svg>
            <span>Network Device Assets</span>
          </h3>
          <span class="text-[11px] font-mono text-noc-muted">{{ filteredDevices.length }} of {{ summary.total || 0 }} devices</span>
        </div>
        <div class="space-y-2 text-xs font-mono">
          <div class="flex items-center gap-2">
            <input
              v-model="searchQuery"
              type="search"
              placeholder="Search router, switch, IP, vendor..."
              class="bg-noc-void border border-noc-border focus:border-cyan-500 rounded-md px-2.5 py-1.5 text-noc-text flex-1 min-w-0 outline-none"
            />
            <button
              type="button"
              @click="fetchDevices"
              class="p-1.5 rounded-md bg-noc-void border border-noc-border hover:border-cyan-500 text-noc-sub hover:text-cyan-300 cursor-pointer shrink-0"
              title="Refresh Network Devices"
              aria-label="Refresh Network Devices"
            >
              <svg class="w-4 h-4" :class="loading ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            </button>
          </div>
          <div class="flex items-center gap-1.5">
            <NocSelect
              v-model="statusFilter"
              class="flex-1"
              full-width
              aria-label="Status Filter"
              :options="[
                { value: 'all', label: 'All Statuses' },
                { value: 'up', label: 'UP' },
                { value: 'degraded', label: 'Degraded' },
                { value: 'down', label: 'DOWN' },
              ]"
            />
            <button
              v-if="searchQuery || statusFilter !== 'all'"
              type="button"
              @click="searchQuery = ''; statusFilter = 'all'"
              class="px-2 py-1 rounded bg-noc-elevated hover:bg-noc-card text-amber-300 font-bold cursor-pointer"
            >Reset</button>
          </div>
        </div>

        <!-- Device List -->
        <div class="space-y-1.5 max-h-[600px] overflow-y-auto custom-scrollbar pr-0.5">
          <div v-if="!loading && filteredDevices.length === 0" class="py-12 text-center text-xs text-noc-muted font-mono">
            No network devices found.
          </div>
          <button
            v-for="d in filteredDevices"
            :key="d.id"
            type="button"
            @click="selectedId = d.id"
            class="w-full text-left p-2.5 rounded-lg border transition cursor-pointer block"
            :class="selectedDevice?.id === d.id ? 'bg-cyan-950/35 border-cyan-500/70' : 'bg-noc-void/60 border-noc-border hover:border-noc-border-strong hover:bg-noc-surface/60'"
          >
            <div class="flex items-center justify-between gap-2">
              <div class="min-w-0">
                <div class="font-semibold text-xs text-noc-text truncate">{{ d.name }}</div>
                <div class="text-[11px] text-noc-muted font-mono truncate">{{ d.ip_address }}:{{ d.snmp_port }} · {{ d.vendor || 'SNMP' }}</div>
              </div>
              <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase border shrink-0" :class="statusBadge(d.status)">
                {{ d.status }}
              </span>
            </div>
            <div class="mt-2 pt-1.5 border-t border-noc-border/50 flex items-center justify-between text-[11px] font-mono text-noc-sub">
              <span v-if="d.wan_interfaces && d.wan_interfaces.length">
                <span class="text-cyan-300">↓ {{ d.wan_interfaces[0].in_mbps }}</span> / <span class="text-emerald-300">↑ {{ d.wan_interfaces[0].out_mbps }} Mbps</span>
              </span>
              <span v-else class="text-noc-muted">No WAN marked</span>
              <span v-if="d.gateway_ip" class="text-noc-muted">GW: {{ d.gateway_latency_ms !== null ? `${d.gateway_latency_ms}ms` : d.gateway_status }}</span>
            </div>
          </button>
        </div>
      </div>

      <!-- Right Pane: Detail & Interface Bandwidth -->
      <div class="lg:col-span-7">
        <NetworkDeviceDetailPane
          :device-summary="selectedDevice"
          :can-manage="canManage"
          :loading="loading"
          @edit="$emit('edit', $event)"
          @updated="fetchDevices"
          @deleted="onDeleted"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { apiFetch } from '../../utils/api'
import NetworkDeviceDetailPane from './NetworkDeviceDetailPane.vue'
import NocSelect from '../common/NocSelect.vue'

defineProps({ canManage: { type: Boolean, default: false } })
const emit = defineEmits(['inspect', 'edit', 'count-updated'])

const devices = ref([])
const summary = ref({ total: 0, up: 0, degraded: 0, down: 0 })
const loading = ref(false)
const searchQuery = ref('')
const statusFilter = ref('all')
const selectedId = ref(null)

const filteredDevices = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return devices.value.filter((d) => {
    if (statusFilter.value !== 'all' && d.status !== statusFilter.value) return false
    if (!q) return true
    return (d.name || '').toLowerCase().includes(q) || (d.ip_address || '').toLowerCase().includes(q) || (d.vendor || '').toLowerCase().includes(q)
  })
})

const selectedDevice = computed(() => {
  if (!filteredDevices.value.length) return null
  return filteredDevices.value.find((d) => d.id === selectedId.value) || filteredDevices.value[0]
})

watch(filteredDevices, (list) => {
  if (list.length && !list.some((d) => d.id === selectedId.value)) {
    selectedId.value = list[0].id
  }
})

function statusBadge(st) {
  if (st === 'up') return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
  if (st === 'degraded') return 'bg-amber-500/15 text-amber-300 border-amber-500/40'
  if (st === 'down') return 'bg-rose-500/15 text-rose-300 border-rose-500/40'
  return 'bg-gray-500/15 text-gray-300 border-gray-500/40'
}

async function fetchDevices() {
  loading.value = true
  try {
    const res = await apiFetch('/api/network-devices')
    if (res.ok) {
      const data = await res.json()
      devices.value = data.devices || []
      summary.value = data.summary || { total: 0, up: 0, degraded: 0, down: 0 }
      emit('count-updated', devices.value.length)
    }
  } catch {
    // Non-fatal polling error; keep last known device list visible
  } finally {
    loading.value = false
  }
}

function onDeleted() {
  selectedId.value = null
  fetchDevices()
}

let pollTimer = null
onMounted(() => {
  fetchDevices()
  pollTimer = setInterval(fetchDevices, 15000)
})
onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
defineExpose({ fetchDevices })
</script>
