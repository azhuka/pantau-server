<template>
  <div class="space-y-3">
    <!-- Host Identity & Specs -->
    <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden">
      <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase">Host Identity &amp; System Specs</div>
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 p-3 text-[11px]">
        <div><span class="text-gray-500">IP / Group:</span> <span class="text-gray-200 font-bold">{{ report.host.ip_address }}</span> · {{ report.host.group_name }}</div>
        <div><span class="text-gray-500">OS / Arch:</span> <span class="text-gray-200">{{ report.host.os_label }} ({{ report.host.arch }})</span></div>
        <div><span class="text-gray-500">Kernel:</span> <span class="text-gray-200">{{ report.host.kernel }}</span></div>
        <div><span class="text-gray-500">Agent:</span> <span class="text-cyan-300 font-bold">v{{ report.host.agent_version }}</span> · {{ report.host.is_online ? 'ONLINE' : 'OFFLINE' }}</div>
        <div><span class="text-gray-500">Platform:</span> <span class="text-gray-200">{{ report.host.platform }} ({{ report.host.vendor }})</span></div>
        <div><span class="text-gray-500">Uptime:</span> <span class="text-gray-200">{{ fmtUptime(report.host.uptime_secs) }}</span></div>
        <div><span class="text-gray-500">Swap:</span> <span class="text-gray-200">{{ fmtBytes(report.host.swap_used_bytes) }} / {{ fmtBytes(report.host.swap_total_bytes) }}</span></div>
        <div><span class="text-gray-500">Flags:</span> <span class="text-gray-200">{{ report.host.is_proxmox_ha ? 'Proxmox HA' : 'Standard' }}{{ report.host.is_maintenance ? ' · Maintenance' : '' }}</span></div>
      </div>
    </div>

    <!-- Physical Disks & SMART -->
    <div v-if="(report.hardware_disks || []).length" class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden">
      <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase">Physical Disks &amp; SMART Health ({{ report.hardware_disks.length }})</div>
      <table class="w-full text-left text-[11px]">
        <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_device') || 'Device' }}</th><th class="py-1.5 px-3">{{ t('col_type') || 'Type' }}</th><th class="py-1.5 px-3">{{ t('col_model') || 'Model' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_size') || 'Size' }}</th><th class="py-1.5 px-3">{{ t('col_smart') || 'SMART' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_temp') || 'Temp' }}</th></tr></thead>
        <tbody class="divide-y divide-gray-800/50">
          <tr v-for="(dk, idx) in report.hardware_disks" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ dk.device }}</td><td class="py-1.5 px-3 text-gray-400">{{ dk.type }}</td><td class="py-1.5 px-3 text-gray-300">{{ dk.model }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ fmtBytes(dk.size_bytes) }}</td><td class="py-1.5 px-3 text-emerald-400">{{ dk.smart_health }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ dk.temp_c != null ? `${dk.temp_c}°C` : '-' }}</td></tr>
        </tbody>
      </table>
    </div>

    <!-- Storage & Network -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Storage Partitions ({{ report.storage.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('ws_col_mount') || 'Mount' }}</th><th class="py-1.5 px-3">{{ t('col_fs') || 'FS' }}</th><th class="py-1.5 px-3 text-right">{{ t('ws_col_used') || 'Used' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_util_pct') || 'Util (%)' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(d, idx) in report.storage" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ d.mount }}</td><td class="py-1.5 px-3 text-gray-400">{{ d.fs }}</td><td class="py-1.5 px-3 text-right text-gray-400">{{ fmtBytes(d.used_bytes) }} / {{ fmtBytes(d.total_bytes) }}</td><td class="py-1.5 px-3 text-right text-cyan-300 font-bold">{{ d.used_pct }}%</td></tr>
          </tbody>
        </table>
      </div>
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Network Interfaces ({{ report.network.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_iface') || 'Interface' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3">{{ t('col_ip') || 'IP / MAC' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_rate') || 'RX / TX' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(n, idx) in report.network" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ n.iface }}</td><td class="py-1.5 px-3"><span :class="n.is_up ? 'text-emerald-400' : 'text-rose-400'">{{ n.is_up ? 'UP' : 'DOWN' }}</span></td><td class="py-1.5 px-3 text-gray-400 truncate max-w-[160px]" :title="(n.ip_addrs || []).join(', ') || n.mac">{{ (n.ip_addrs || []).join(', ') || n.mac }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ Math.round(n.rx_rate) }} / {{ Math.round(n.tx_rate) }} B/s</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Services & Top Processes -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Monitored Services ({{ report.services.length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_service') || 'Service' }}</th><th class="py-1.5 px-3">{{ t('col_status') || 'Status' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_conns') || 'Conns' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_uptime') || 'Uptime' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(s, idx) in report.services" :key="idx"><td class="py-1.5 px-3 text-gray-200 font-bold">{{ s.service_name }}</td><td class="py-1.5 px-3"><span :class="s.status === 'UP' ? 'text-emerald-400' : 'text-rose-400'">{{ s.status }}</span></td><td class="py-1.5 px-3 text-right text-gray-400">{{ s.connections }}</td><td class="py-1.5 px-3 text-right text-gray-300">{{ s.uptime_pct != null ? `${s.uptime_pct}%` : '-' }}</td></tr>
          </tbody>
        </table>
      </div>
      <div class="bg-noc-void border border-gray-800 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
        <div class="px-3 py-1.5 bg-noc-surface border-b border-gray-800 text-[10px] font-bold text-cyan-300 uppercase sticky top-0">Top Processes (CPU {{ (report.top_processes || []).length }})</div>
        <table class="w-full text-left text-[11px]">
          <thead><tr class="border-b border-gray-800 text-[10px] text-gray-400 uppercase"><th class="py-1.5 px-3">{{ t('col_pid') || 'PID' }}</th><th class="py-1.5 px-3">{{ t('col_process') || 'Command' }}</th><th class="py-1.5 px-3">{{ t('col_user') || 'User' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_cpu') || 'CPU%' }}</th><th class="py-1.5 px-3 text-right">{{ t('col_mem') || 'MEM%' }}</th></tr></thead>
          <tbody class="divide-y divide-gray-800/50">
            <tr v-for="(pr, idx) in (report.top_processes || [])" :key="idx"><td class="py-1.5 px-3 text-gray-400">{{ pr.pid }}</td><td class="py-1.5 px-3 text-gray-200 font-bold">{{ pr.comm }}</td><td class="py-1.5 px-3 text-gray-400">{{ pr.user }}</td><td class="py-1.5 px-3 text-right text-cyan-300">{{ pr.cpu }}%</td><td class="py-1.5 px-3 text-right text-emerald-400">{{ pr.mem }}%</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../../i18n'
const { t } = useI18n()
defineProps({ report: { type: Object, required: true }, fmtBytes: { type: Function, required: true } })
const fmtUptime = (secs) => {
  const s = Number(secs || 0)
  const d = Math.floor(s / 86400)
  const h = Math.floor((s % 86400) / 3600)
  return `${d}d ${h}h`
}
</script>
