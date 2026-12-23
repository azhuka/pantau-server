<template>
  <div class="noc-panel rounded-xl p-4 flex flex-col min-h-[520px]">
    <div v-if="!deviceSummary" class="flex-1 flex flex-col items-center justify-center text-center py-16 px-4 text-noc-muted text-xs">
      <svg class="w-10 h-10 mb-3 text-noc-border-strong" :class="loading ? 'animate-pulse text-cyan-400' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <rect x="2" y="2" width="20" height="8" rx="2" ry="2"/><rect x="2" y="14" width="20" height="8" rx="2" ry="2"/>
        <line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
      </svg>
      <p class="font-semibold text-noc-sub">{{ loading ? 'Loading Network Devices...' : 'No Device Selected' }}</p>
      <p class="mt-1 max-w-xs">{{ loading ? 'Fetching SNMP device status and interface telemetry.' : 'Select a router, switch, or firewall from the list on the left to inspect its WAN bandwidth, ISP gateway latency, and interfaces.' }}</p>
    </div>

    <template v-else>
      <!-- Header & Direct Controls -->
      <div class="flex flex-wrap items-start justify-between gap-3 pb-3.5 border-b border-noc-border">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span v-if="activeDevice.vendor" class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase bg-cyan-950/70 text-cyan-300 border border-cyan-700/50">
              {{ activeDevice.vendor }}
            </span>
            <h3 class="text-base font-bold text-noc-text truncate">{{ activeDevice.name }}</h3>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold uppercase border" :class="statusBadge(activeDevice.status)">
              {{ activeDevice.status }}
            </span>
          </div>
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-mono text-noc-muted mt-1">
            <span class="text-noc-sub">{{ activeDevice.ip_address }}:{{ activeDevice.snmp_port }}</span>
            <template v-if="activeDevice.sys_name">
              <span>·</span>
              <span>{{ activeDevice.sys_name }}</span>
            </template>
            <template v-if="activeDevice.sys_descr">
              <span>·</span>
              <span class="truncate max-w-md" :title="activeDevice.sys_descr">{{ activeDevice.sys_descr }}</span>
            </template>
          </div>
        </div>

        <div v-if="canManage" class="flex flex-wrap items-center gap-1.5 shrink-0 text-xs">
          <button
            type="button"
            @click="pollNow"
            :disabled="polling"
            class="px-2.5 py-1.5 rounded-md bg-cyan-950/60 hover:bg-cyan-900/70 text-cyan-300 border border-cyan-700/60 font-semibold transition cursor-pointer flex items-center gap-1.5 disabled:opacity-38 disabled:cursor-not-allowed"
            :title="polling ? 'SNMP poll in progress' : 'Fetch fresh SNMP metrics immediately'"
          >
            <svg class="w-3.5 h-3.5" :class="polling ? 'animate-spin' : ''" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
            <span>{{ polling ? 'Polling...' : 'Poll Now' }}</span>
          </button>
          <button
            type="button"
            @click="$emit('edit', activeDevice)"
            class="px-2.5 py-1.5 rounded-md bg-noc-void hover:bg-noc-elevated text-noc-text border border-noc-border hover:border-noc-border-strong font-semibold transition cursor-pointer flex items-center gap-1.5"
            title="Edit device settings"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
            <span>Edit</span>
          </button>
          <button
            type="button"
            @click="deleteDevice"
            :disabled="deleting"
            class="px-2.5 py-1.5 rounded-md bg-rose-950/40 hover:bg-rose-900/60 text-rose-300 border border-rose-800/60 font-semibold transition cursor-pointer flex items-center gap-1.5 disabled:opacity-38 disabled:cursor-not-allowed"
            title="Remove this network device and its interface history"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
            <span>Delete</span>
          </button>
        </div>
      </div>

      <!-- KPI Cards -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mt-3.5 font-mono text-xs">
        <div class="p-2.5 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Current router processor load (high >85% can slow down network traffic)">
          <div class="text-[10px] text-noc-muted uppercase font-bold">CPU Load</div>
          <div class="text-base font-bold text-noc-text mt-0.5">{{ activeDevice.cpu_pct !== null && activeDevice.cpu_pct !== undefined ? `${activeDevice.cpu_pct}%` : '-' }}</div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Current RAM usage on the device">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Memory Usage</div>
          <div class="text-base font-bold text-noc-text mt-0.5">{{ activeDevice.mem_pct !== null && activeDevice.mem_pct !== undefined ? `${activeDevice.mem_pct}%` : '-' }}</div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="How long the device has been running continuously without a reboot">
          <div class="text-[10px] text-noc-muted uppercase font-bold">Uptime</div>
          <div class="text-base font-bold text-noc-text mt-0.5">{{ formatUptime(activeDevice.uptime_secs) }}</div>
        </div>
        <div class="p-2.5 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Ping check to your upstream ISP gateway IP">
          <div class="text-[10px] text-noc-muted uppercase font-bold">ISP Gateway Ping</div>
          <div class="text-base font-bold mt-0.5" :class="activeDevice.gateway_status === 'up' ? 'text-emerald-400' : 'text-noc-muted'">
            {{ activeDevice.gateway_ip ? `${(activeDevice.gateway_status || 'unknown').toUpperCase()} (${activeDevice.gateway_latency_ms ?? '-'}ms)` : 'Not Set' }}
          </div>
        </div>
      </div>

      <!-- Interfaces & ISP Bandwidth Table -->
      <div class="mt-4 space-y-2 flex-1 flex flex-col min-h-0">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h4 class="text-xs font-bold text-noc-text uppercase tracking-wider">Interfaces &amp; ISP Bandwidth</h4>
          <span class="text-[11px] text-noc-muted">Mark WAN port &amp; set ISP Capacity (Mbps) to track saturation.</span>
        </div>

        <div v-if="detailLoading && !detail" class="py-10 text-center text-xs font-mono text-noc-muted">
          Loading interfaces...
        </div>
        <div v-else-if="!detail?.interfaces?.length" class="py-10 text-center text-xs font-mono text-noc-muted border border-noc-border rounded-lg bg-noc-void/40">
          No SNMP interfaces discovered yet. Click Poll Now to discover ports.
        </div>
        <div v-else class="overflow-x-auto border border-noc-border rounded-lg max-h-[380px] overflow-y-auto custom-scrollbar">
          <table class="w-full text-left border-collapse text-xs">
            <thead class="sticky top-0 z-10">
              <tr class="bg-noc-void border-b border-noc-border text-[10px] uppercase text-noc-muted">
                <th class="py-2 px-3">Interface</th>
                <th class="py-2 px-3">Link</th>
                <th class="py-2 px-3">Port Speed</th>
                <th class="py-2 px-3">Download / Upload</th>
                <th class="py-2 px-3">ISP Cap (Mbps)</th>
                <th class="py-2 px-3">Available</th>
                <th class="py-2 px-3">Errors</th>
                <th class="py-2 px-3 text-center">WAN</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-noc-border/60 font-mono">
              <tr v-for="iface in detail.interfaces" :key="iface.id" class="hover:bg-noc-card-hover/40">
                <td class="py-2 px-3">
                  <div class="font-semibold text-noc-text">{{ iface.if_name }}</div>
                  <div v-if="iface.if_alias" class="text-[10px] text-noc-muted">{{ iface.if_alias }}</div>
                </td>
                <td class="py-2 px-3">
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase" :class="iface.oper_status === 'up' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'">{{ iface.oper_status }}</span>
                </td>
                <td class="py-2 px-3 text-noc-sub">{{ iface.speed_mbps ? `${iface.speed_mbps} Mbps` : '-' }}</td>
                <td class="py-2 px-3 whitespace-nowrap">
                  <span class="text-cyan-300">↓ {{ iface.in_mbps }}</span> / <span class="text-emerald-300">↑ {{ iface.out_mbps }} Mbps</span>
                  <span v-if="iface.utilization_pct !== null" class="text-[10px] text-noc-muted ml-1">({{ iface.utilization_pct }}%)</span>
                </td>
                <td class="py-2 px-3">
                  <input
                    v-if="canManage"
                    type="number"
                    min="0"
                    step="1"
                    :value="iface.isp_capacity_mbps || ''"
                    placeholder="Auto"
                    @change="saveIface(iface, { isp_capacity_mbps: $event.target.value })"
                    class="w-20 bg-noc-void border border-noc-border rounded px-2 py-1 text-noc-text text-[11px] outline-none focus:border-cyan-500"
                  />
                  <span v-else>{{ iface.isp_capacity_mbps || '-' }}</span>
                </td>
                <td class="py-2 px-3 text-noc-sub">{{ iface.available_mbps !== null ? `${iface.available_mbps} Mbps` : '-' }}</td>
                <td class="py-2 px-3" :class="(iface.in_errors + iface.out_errors) > 0 ? 'text-amber-300' : 'text-noc-muted'">{{ iface.in_errors + iface.out_errors }}</td>
                <td class="py-2 px-3 text-center">
                  <input type="checkbox" :checked="iface.is_wan" :disabled="!canManage" @change="saveIface(iface, { is_wan: $event.target.checked })" class="cursor-pointer accent-cyan-400 disabled:opacity-38 disabled:cursor-not-allowed" title="Mark this interface as your main ISP internet uplink (WAN)" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { apiFetch } from '../../utils/api'
import { useToast, confirmAction } from '../../utils/useToast'

const props = defineProps({
  deviceSummary: { type: Object, default: null },
  canManage: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
})
const emit = defineEmits(['edit', 'updated', 'deleted'])
const toast = useToast()

const detail = ref(null)
const detailLoading = ref(false)
const polling = ref(false)
const deleting = ref(false)

const activeDevice = computed(() => detail.value?.device || props.deviceSummary || {})

async function loadDetail(id) {
  if (!id) { detail.value = null; return }
  detailLoading.value = true
  try {
    const res = await apiFetch(`/api/network-devices/${id}`)
    if (res.ok) detail.value = await res.json()
  } finally {
    detailLoading.value = false
  }
}

watch(() => props.deviceSummary?.id, (newId, oldId) => {
  if (newId !== oldId) {
    detail.value = null
    loadDetail(newId)
  }
}, { immediate: true })

async function pollNow() {
  if (!props.deviceSummary?.id) return
  polling.value = true
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceSummary.id}/poll`, { method: 'POST' })
    if (res.ok) {
      detail.value = await res.json()
      emit('updated')
      toast.success('SNMP poll completed')
    } else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'SNMP poll failed')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error polling device')
  } finally {
    polling.value = false
  }
}

async function saveIface(iface, patch) {
  if (!props.deviceSummary?.id) return
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceSummary.id}/interfaces/${iface.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    })
    if (res.ok) {
      await loadDetail(props.deviceSummary.id)
      emit('updated')
      toast.success(`Interface ${iface.if_name} updated`)
    } else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'Failed to update interface')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error updating interface')
  }
}

async function deleteDevice() {
  if (!props.deviceSummary?.id) return
  const ok = await confirmAction({
    title: 'Delete Network Device',
    message: `Delete network device "${props.deviceSummary.name || props.deviceSummary.ip_address}" and its interface history?`,
    confirmText: 'Delete',
    variant: 'danger',
  })
  if (!ok) return
  deleting.value = true
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceSummary.id}`, { method: 'DELETE' })
    if (res.ok) {
      toast.success('Network device deleted')
      detail.value = null
      emit('deleted')
    } else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'Failed to delete network device')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error deleting device')
  } finally {
    deleting.value = false
  }
}

function statusBadge(st) {
  if (st === 'up') return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
  if (st === 'degraded') return 'bg-amber-500/15 text-amber-300 border-amber-500/40'
  if (st === 'down') return 'bg-rose-500/15 text-rose-300 border-rose-500/40'
  return 'bg-gray-500/15 text-gray-300 border-gray-500/40'
}

function formatUptime(secs) {
  if (secs === null || secs === undefined) return '-'
  const d = Math.floor(secs / 86400)
  const h = Math.floor((secs % 86400) / 3600)
  return d > 0 ? `${d}d ${h}h` : `${h}h`
}
</script>
