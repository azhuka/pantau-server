<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-noc-surface border border-noc-border rounded-xl w-full max-w-5xl max-h-[88vh] flex flex-col shadow-2xl overflow-hidden">
      <div class="px-5 py-3.5 border-b border-noc-border flex items-center justify-between shrink-0">
        <div>
          <h3 class="text-sm font-bold text-noc-text flex items-center gap-2">
            <span>{{ detail?.device?.name || 'Network Device' }}</span>
            <span class="text-xs font-mono text-noc-muted">{{ detail?.device?.ip_address }}</span>
            <span v-if="detail?.device?.vendor" class="px-2 py-0.5 rounded text-[10px] font-mono bg-noc-elevated border border-noc-border text-cyan-300">{{ detail.device.vendor }}</span>
          </h3>
          <p class="text-[11px] text-noc-muted font-mono truncate max-w-2xl mt-0.5">{{ detail?.device?.sys_descr || 'SNMP Auto-Discovery' }}</p>
        </div>
        <div class="flex items-center gap-2">
          <button v-if="canManage" type="button" @click="pollNow" :disabled="polling" class="px-2.5 py-1 rounded border border-noc-border bg-noc-void hover:border-cyan-500 text-xs text-noc-sub hover:text-cyan-300 cursor-pointer" title="Fetch fresh SNMP metrics immediately without waiting for the next auto-poll cycle">
            {{ polling ? 'Polling...' : 'Poll Now' }}
          </button>
          <button v-if="canManage" type="button" @click="deleteDevice" class="px-2.5 py-1 rounded border border-rose-500/40 bg-rose-500/10 hover:bg-rose-500/20 text-xs text-rose-300 cursor-pointer" title="Remove this network device and its interface history">Delete</button>
          <button type="button" @click="$emit('close')" class="p-1.5 text-noc-muted hover:text-noc-text cursor-pointer" title="Close" aria-label="Close">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
      </div>

      <div class="p-5 overflow-y-auto space-y-4 text-xs" v-if="detail">
        <!-- Overview Cards -->
        <div class="grid grid-cols-2 md:grid-cols-4 gap-3 font-mono">
          <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Current router processor load (high >85% can slow down network traffic)">
            <div class="text-[10px] text-noc-muted uppercase">CPU Load</div>
            <div class="text-lg font-bold text-noc-text mt-0.5">{{ detail.device.cpu_pct !== null ? `${detail.device.cpu_pct}%` : '-' }}</div>
          </div>
          <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Current RAM usage on the device">
            <div class="text-[10px] text-noc-muted uppercase">Memory Usage</div>
            <div class="text-lg font-bold text-noc-text mt-0.5">{{ detail.device.mem_pct !== null ? `${detail.device.mem_pct}%` : '-' }}</div>
          </div>
          <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="How long the router has been running continuously without a reboot">
            <div class="text-[10px] text-noc-muted uppercase">Uptime</div>
            <div class="text-lg font-bold text-noc-text mt-0.5">{{ formatUptime(detail.device.uptime_secs) }}</div>
          </div>
          <div class="p-3 rounded-lg bg-noc-void/70 border border-noc-border cursor-help" title="Ping check to your upstream ISP gateway IP to detect ISP-side outages or high latency">
            <div class="text-[10px] text-noc-muted uppercase">ISP Gateway Ping</div>
            <div class="text-lg font-bold mt-0.5" :class="detail.device.gateway_status === 'up' ? 'text-emerald-400' : 'text-noc-muted'">
              {{ detail.device.gateway_ip ? `${detail.device.gateway_status.toUpperCase()} (${detail.device.gateway_latency_ms ?? '-'}ms)` : 'Not Configured' }}
            </div>
          </div>
        </div>

        <!-- Interfaces Table -->
        <div>
          <div class="flex items-center justify-between mb-2">
            <h4 class="font-bold text-noc-text uppercase tracking-wider">Interfaces &amp; ISP Bandwidth</h4>
            <span class="text-[11px] text-noc-muted">Mark WAN port &amp; set ISP Capacity (Mbps) to track saturation &amp; available bandwidth.</span>
          </div>
          <div class="overflow-x-auto border border-noc-border rounded-lg">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-noc-void/80 border-b border-noc-border text-[10px] uppercase text-noc-muted">
                  <th class="py-2 px-3 cursor-help" title="Physical port (ether/sfp), VLAN, or tunnel interface name on the device">Interface</th>
                  <th class="py-2 px-3 cursor-help" title="UP: Cable/link is connected | DOWN: Cable unplugged or port disabled">Link</th>
                  <th class="py-2 px-3 cursor-help" title="Physical hardware link speed negotiated by the port (e.g. 1000 Mbps = 1 Gbps)">Port Speed</th>
                  <th class="py-2 px-3 cursor-help" title="Live incoming (Download) and outgoing (Upload) traffic speed in Mbps">Download / Upload</th>
                  <th class="py-2 px-3 cursor-help" title="Enter your subscribed ISP internet speed (in Mbps) on your WAN port to calculate usage % and remaining bandwidth">ISP Cap (Mbps)</th>
                  <th class="py-2 px-3 cursor-help" title="Remaining unused bandwidth based on ISP Cap (or physical Port Speed if ISP Cap is empty)">Available</th>
                  <th class="py-2 px-3 cursor-help" title="Total packet errors since last reboot (sudden spikes on physical ports indicate bad cables or SFP)">Errors</th>
                  <th class="py-2 px-3 text-center cursor-help" title="Check this box if this port is your main internet uplink to the ISP">WAN</th>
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
                  <td class="py-2 px-3">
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
                    <input type="checkbox" :checked="iface.is_wan" :disabled="!canManage" @change="saveIface(iface, { is_wan: $event.target.checked })" class="cursor-pointer accent-cyan-400" title="Mark this interface as your main ISP internet uplink (WAN)" />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { apiFetch } from '../../../utils/api'
import { useToast, confirmAction } from '../../../utils/useToast'
import { useModalEsc } from '../../../utils/useModalEsc'

const props = defineProps({ isOpen: Boolean, deviceId: { type: Number, default: null }, canManage: Boolean })
const emit = defineEmits(['close', 'updated'])
const toast = useToast()
useModalEsc(() => props.isOpen, () => emit('close'))

const detail = ref(null)
const polling = ref(false)

async function loadDetail() {
  if (!props.deviceId) return
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceId}`)
    if (res.ok) detail.value = await res.json()
    else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'Failed to load network device')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error loading device')
  }
}

watch(() => [props.isOpen, props.deviceId], ([open]) => { if (open) loadDetail() })

async function pollNow() {
  polling.value = true
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceId}/poll`, { method: 'POST' })
    if (res.ok) { detail.value = await res.json(); emit('updated'); toast.success('SNMP poll completed') }
    else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'SNMP poll failed')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error polling device')
  } finally { polling.value = false }
}

async function saveIface(iface, patch) {
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceId}/interfaces/${iface.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    })
    if (res.ok) { await loadDetail(); emit('updated'); toast.success(`Interface ${iface.if_name} updated`) }
    else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'Failed to update interface')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error updating interface')
  }
}

async function deleteDevice() {
  const ok = await confirmAction({
    title: 'Delete Network Device',
    message: 'Delete this network device and its interface history?',
    confirmText: 'Delete',
    variant: 'danger',
  })
  if (!ok) return
  try {
    const res = await apiFetch(`/api/network-devices/${props.deviceId}`, { method: 'DELETE' })
    if (res.ok) { toast.success('Network device deleted'); emit('updated'); emit('close') }
    else {
      const errData = await res.json().catch(() => ({}))
      toast.error(errData.detail || 'Failed to delete network device')
    }
  } catch (err) {
    toast.error(err?.message || 'Network error deleting device')
  }
}

function formatUptime(secs) {
  if (secs === null || secs === undefined) return '-'
  const d = Math.floor(secs / 86400)
  const h = Math.floor((secs % 86400) / 3600)
  return d > 0 ? `${d}d ${h}h` : `${h}h`
}
</script>
