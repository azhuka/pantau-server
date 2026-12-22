<template>
  <div class="noc-panel rounded-xl p-4 space-y-3 font-mono">

    <div class="flex items-center justify-between flex-wrap gap-2 border-b border-cyan-500/20 pb-2">
      <div>
        <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Network Interfaces</h3>
        <p class="text-[11px] text-gray-400">Gateway, DNS, and interface throughput</p>
      </div>
      <div class="flex items-center flex-wrap gap-1.5 text-[10.5px]">
        <span v-if="!isOnline" class="px-2 py-0.5 rounded bg-amber-950/70 border border-amber-700/60 text-amber-300 font-bold uppercase text-[10px]">OFFLINE · LAST SNAPSHOT</span>
        <span class="px-2 py-0.5 rounded bg-noc-void border border-gray-700 text-gray-300">GW: <strong class="text-cyan-300">{{ netHw.gateway || '-' }}</strong></span>
        <span class="px-2 py-0.5 rounded bg-noc-void border border-gray-700 text-gray-300">DNS: <strong class="text-cyan-300">{{ dnsText }}</strong></span>
        <span class="px-2 py-0.5 rounded bg-noc-void border border-cyan-800/60 text-gray-300">IP: <strong class="text-cyan-300">{{ server?.ip_address || '-' }}</strong></span>
      </div>
    </div>

    <div v-if="ifaces.length === 0" class="text-xs text-gray-500 py-4 text-center">No network interfaces reported.</div>
    <div v-else class="overflow-x-auto">
      <table class="w-full text-left text-xs border-collapse">
        <thead>
          <tr class="border-b border-cyan-500/20 text-gray-400 uppercase font-bold tracking-wider">
            <th class="pb-2">{{ t('th_iface') }}</th>
            <th class="pb-2">{{ t('th_ip_addr') }}</th>
            <th class="pb-2">{{ t('th_mac_addr') }}</th>
            <th class="pb-2">{{ t('th_speed') }}</th>
            <th class="pb-2 text-center">{{ t('th_status') }}</th>
            <th class="pb-2 text-right">{{ t('th_rx_total') }}</th>
            <th class="pb-2 text-right">{{ t('th_tx_total') }}</th>
            <th class="pb-2 text-right">{{ t('th_rx_rate') }}</th>
            <th class="pb-2 text-right">{{ t('th_tx_rate') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40">
          <tr v-for="n in ifaces" :key="n.iface" class="hover:bg-cyan-950/20">
            <td class="py-2 font-bold text-cyan-300">{{ n.iface }}</td>
            <td class="py-2 text-gray-200">{{ (n.ip_addrs && n.ip_addrs.length ? n.ip_addrs.join(', ') : server?.ip_address) || '-' }}</td>
            <td class="py-2 text-gray-400">{{ n.mac || '-' }}</td>
            <td class="py-2 text-gray-300">{{ n.speed || '-' }}</td>
            <td class="py-2 text-center">
              <span
                v-if="!isOnline"
                class="px-1.5 py-0.2 rounded text-[10px] font-bold uppercase border bg-slate-800 text-slate-300 border-slate-600"
                :title="`Host offline (last known interface state: ${n.is_up ? 'UP' : 'DOWN'})`"
              >
                OFFLINE
              </span>
              <span
                v-else
                class="px-1.5 py-0.2 rounded text-[10px] font-bold uppercase border"
                :class="n.is_up ? 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60' : 'bg-rose-950/80 text-rose-300 border-rose-700/60'"
              >
                {{ n.is_up ? 'UP' : 'DOWN' }}
              </span>
            </td>
            <td class="py-2 text-right text-gray-300">{{ formatBytes(n.rx) }}</td>
            <td class="py-2 text-right text-gray-300">{{ formatBytes(n.tx) }}</td>
            <td class="py-2 text-right font-semibold" :class="isOnline ? 'text-cyan-300' : 'text-gray-500'" :title="isOnline ? '' : `Last reported before offline: ${formatBytes(n.rx_rate || 0)}/s`">
              {{ isOnline ? `${formatBytes(n.rx_rate || 0)}/s` : '-' }}
            </td>
            <td class="py-2 text-right font-semibold" :class="isOnline ? 'text-emerald-300' : 'text-gray-500'" :title="isOnline ? '' : `Last reported before offline: ${formatBytes(n.tx_rate || 0)}/s`">
              {{ isOnline ? `${formatBytes(n.tx_rate || 0)}/s` : '-' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../../i18n'
import { formatBytes, isServerOnline } from '../../../utils/formatters'

const props = defineProps({ server: { type: Object, default: null } })
const { t } = useI18n()
const isOnline = computed(() => isServerOnline(props.server))

const netHw = computed(() => props.server?.hardware?.network || {})
const dnsText = computed(() => {
  const d = netHw.value?.dns
  return Array.isArray(d) && d.length ? d.join(', ') : '-'
})
const ifaces = computed(() => {
  const list = props.server?.metrics?.net
  return Array.isArray(list) ? list : []
})
</script>
