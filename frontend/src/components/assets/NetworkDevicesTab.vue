<template>
  <div class="space-y-4">
    <!-- KPI Strip -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5 font-mono">
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-cyan-400 cursor-help" title="Total routers, switches, or firewalls registered via SNMP">
        <div class="text-[11px] text-gray-400 uppercase font-bold">Total Devices</div>
        <div class="text-xl font-black text-gray-100 mt-0.5">{{ summary.total || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-emerald-400 cursor-help" title="Devices reachable and operating normally">
        <div class="text-[11px] text-gray-400 uppercase font-bold">Healthy (UP)</div>
        <div class="text-xl font-black text-emerald-400 mt-0.5">{{ summary.up || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-amber-400 cursor-help" title="Device is reachable, but WAN link, ISP gateway, CPU, or bandwidth has an issue">
        <div class="text-[11px] text-gray-400 uppercase font-bold">Degraded</div>
        <div class="text-xl font-black text-amber-400 mt-0.5">{{ summary.degraded || 0 }}</div>
      </div>
      <div class="noc-panel p-3 rounded-lg border-l-2 border-l-rose-500 cursor-help" title="Device is not responding to SNMP (check power, network, or SNMP settings)">
        <div class="text-[11px] text-gray-400 uppercase font-bold">Unreachable</div>
        <div class="text-xl font-black text-rose-400 mt-0.5">{{ summary.down || 0 }}</div>
      </div>
    </div>

    <!-- Filter & Table -->
    <div class="noc-panel rounded-xl p-4 space-y-3 mb-8">
      <div class="p-3 rounded-lg bg-noc-void/80 border border-gray-800/80 flex flex-wrap items-center justify-between gap-2.5 text-xs font-mono">
        <div class="flex flex-wrap items-center gap-2 flex-1">
          <input v-model="searchQuery" type="search" placeholder="Search router, switch, IP, vendor..." class="bg-noc-void border border-gray-700 focus:border-cyan-500 rounded px-2.5 py-1.5 text-gray-100 flex-1 min-w-[180px] max-w-xs outline-none" />
          <select v-model="statusFilter" class="bg-noc-void border border-gray-700 rounded px-2.5 py-1.5 text-gray-200 outline-none cursor-pointer">
            <option value="all">All Statuses</option>
            <option value="up">UP</option>
            <option value="degraded">Degraded</option>
            <option value="down">DOWN</option>
          </select>
        </div>
        <button type="button" @click="fetchDevices" class="px-2.5 py-1.5 rounded bg-noc-void border border-gray-700 hover:border-cyan-500 text-gray-300 hover:text-cyan-300 cursor-pointer" title="Fetch latest status now (auto-refreshes every 15s)">
          Refresh
        </button>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="border-b border-noc-border text-[11px] uppercase tracking-wider text-noc-muted">
              <th class="py-2.5 px-3 cursor-help" title="Device name, detected brand (e.g. MikroTik, Cisco), and router hostname">Device / Vendor</th>
              <th class="py-2.5 px-3 cursor-help" title="Management IP address and SNMP UDP port (default 161)">IP Address</th>
              <th class="py-2.5 px-3 cursor-help" title="UP: Normal | DEGRADED: WAN down, ISP gateway unreachable, or high load | DOWN: Unreachable">Status</th>
              <th class="py-2.5 px-3 cursor-help" title="Router processor (CPU) and memory (RAM) usage percentage">CPU / RAM</th>
              <th class="py-2.5 px-3 cursor-help" title="Live Download and Upload speed on your marked WAN internet port">WAN Bandwidth</th>
              <th class="py-2.5 px-3 cursor-help" title="Ping status and latency to your upstream ISP gateway IP">Gateway</th>
              <th class="py-2.5 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-noc-border/60">
            <tr v-if="!loading && pagedDevices.length === 0">
              <td colspan="7" class="py-8 text-center text-noc-muted">No network devices registered yet.</td>
            </tr>
            <tr v-for="d in pagedDevices" :key="d.id" @click="$emit('inspect', d)" class="hover:bg-noc-card-hover/60 cursor-pointer transition-colors">
              <td class="py-2.5 px-3">
                <div class="font-semibold text-noc-text">{{ d.name }}</div>
                <div class="text-[11px] text-noc-muted font-mono">{{ d.vendor }} <span v-if="d.sys_name">· {{ d.sys_name }}</span></div>
              </td>
              <td class="py-2.5 px-3 font-mono text-noc-sub">{{ d.ip_address }}:{{ d.snmp_port }}</td>
              <td class="py-2.5 px-3">
                <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase border cursor-help" :class="statusBadge(d.status)" title="UP: Normal | DEGRADED: WAN/Gateway/Load issue | DOWN: SNMP unreachable">{{ d.status }}</span>
              </td>
              <td class="py-2.5 px-3 font-mono text-noc-sub">
                <span>{{ d.cpu_pct !== null ? `${d.cpu_pct}%` : '-' }}</span>
                <span class="text-noc-muted"> / </span>
                <span>{{ d.mem_pct !== null ? `${d.mem_pct}%` : '-' }}</span>
              </td>
              <td class="py-2.5 px-3 font-mono">
                <div v-if="d.wan_interfaces && d.wan_interfaces.length">
                  <span class="text-cyan-300">↓ {{ d.wan_interfaces[0].in_mbps }}</span>
                  <span class="text-noc-muted"> / </span>
                  <span class="text-emerald-300">↑ {{ d.wan_interfaces[0].out_mbps }} Mbps</span>
                  <span v-if="d.wan_interfaces[0].utilization_pct !== null" class="ml-1.5 text-[10px] text-noc-muted">({{ d.wan_interfaces[0].utilization_pct }}%)</span>
                </div>
                <span v-else class="text-noc-muted text-[11px] cursor-help" title="Click this row and check the WAN box on your main internet port to track WAN speed">No WAN marked</span>
              </td>
              <td class="py-2.5 px-3 font-mono text-noc-sub">
                <span v-if="d.gateway_ip">{{ d.gateway_status.toUpperCase() }} <span v-if="d.gateway_latency_ms !== null">({{ d.gateway_latency_ms }}ms)</span></span>
                <span v-else class="text-noc-muted">-</span>
              </td>
              <td class="py-2.5 px-3 text-right" @click.stop>
                <div class="inline-flex items-center gap-1">
                  <button type="button" @click="$emit('inspect', d)" class="w-[26px] h-[26px] rounded bg-noc-void border border-noc-border hover:border-cyan-500 text-noc-sub hover:text-cyan-300 inline-flex items-center justify-center cursor-pointer" title="Inspect Device & Interfaces">
                    <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                  </button>
                  <button v-if="canManage" type="button" @click="$emit('edit', d)" class="w-[26px] h-[26px] rounded bg-noc-void border border-noc-border hover:border-amber-500 text-noc-sub hover:text-amber-300 inline-flex items-center justify-center cursor-pointer" title="Edit Device">
                    <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <NocTablePagination v-model:page="page" v-model:pageSize="pageSize" :total="filteredDevices.length" unitLabel="devices" :pageSizeOptions="[10, 25, 50]" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { apiFetch } from '../../utils/api'
import NocTablePagination from '../common/NocTablePagination.vue'

defineProps({ canManage: { type: Boolean, default: false } })
const emit = defineEmits(['inspect', 'edit', 'count-updated'])

const devices = ref([])
const summary = ref({ total: 0, up: 0, degraded: 0, down: 0 })
const loading = ref(false)
const searchQuery = ref('')
const statusFilter = ref('all')
const page = ref(1)
const pageSize = ref(10)

const filteredDevices = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return devices.value.filter((d) => {
    if (statusFilter.value !== 'all' && d.status !== statusFilter.value) return false
    if (!q) return true
    return (d.name || '').toLowerCase().includes(q) || (d.ip_address || '').toLowerCase().includes(q) || (d.vendor || '').toLowerCase().includes(q)
  })
})

const pagedDevices = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredDevices.value.slice(start, start + pageSize.value)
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
  } finally {
    loading.value = false
  }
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
