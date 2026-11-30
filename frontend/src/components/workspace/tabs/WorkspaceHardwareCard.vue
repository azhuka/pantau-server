<template>
  <div class="hud-tactical-card rounded-xl p-4 space-y-3 font-mono">
    <span class="hud-corner-tr"></span>
    <span class="hud-corner-bl"></span>

    <div class="flex items-center justify-between border-b border-cyan-500/20 pb-2">
      <div>
        <h3 class="text-xs font-bold text-cyan-400 uppercase tracking-wider">Hardware &amp; OS Platform</h3>
        <p class="text-[11px] text-gray-400">CPU, memory, virtualization platform, OS, and physical/virtual storage devices</p>
      </div>
      <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-cyan-950/80 text-cyan-300 border border-cyan-700/60">
        {{ hw?.platform?.platform_label || hw?.platform?.virt || server?.platform_label || 'Linux' }}
      </span>
    </div>

    <!-- 4-Column Hardware / Memory / Platform / OS Cards -->
    <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 text-xs">
      <!-- 1. Processor (CPU) -->
      <div class="p-3 rounded-lg bg-[#060a14] border border-gray-800/80 space-y-1.5">
        <div class="flex items-center justify-between border-b border-gray-800 pb-1.5">
          <span class="font-bold text-cyan-300">Processor (CPU)</span>
          <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-cyan-950 text-cyan-300 border border-cyan-800/60">
            {{ hw?.cpu?.cores || 1 }} CORES
          </span>
        </div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Model</span><span class="text-gray-200 font-semibold truncate text-right" :title="hw?.cpu?.model">{{ hw?.cpu?.model || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Arch</span><span class="text-gray-200 font-semibold">{{ server?.arch || hw?.cpu?.arch || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Clock</span><span class="text-gray-200 font-semibold">{{ hw?.cpu?.mhz ? `${hw.cpu.mhz} MHz` : '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Cache</span><span class="text-gray-200 font-semibold">{{ hw?.cpu?.cache || '-' }}</span></div>
      </div>

      <!-- 2. Memory Capacity -->
      <div class="p-3 rounded-lg bg-[#060a14] border border-gray-800/80 space-y-1.5">
        <div class="flex items-center justify-between border-b border-gray-800 pb-1.5">
          <span class="font-bold text-emerald-300">Memory (RAM &amp; Swap)</span>
          <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-800/60">RAM</span>
        </div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Total RAM</span><span class="text-gray-200 font-semibold">{{ formatBytes(hw?.memory?.ram_total || server?.metrics?.mem_total) }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Total Swap</span><span class="text-gray-200 font-semibold">{{ formatBytes(hw?.memory?.swap_total || server?.metrics?.swap_total) }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">OOM Kills</span><span :class="(hw?.memory?.oom_kills ?? 0) > 0 ? 'text-rose-400 font-bold' : 'text-emerald-300 font-semibold'">{{ hw?.memory?.oom_kills ?? 0 }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Allocation</span><span class="text-gray-200 font-semibold">{{ hw?.memory?.allocation || 'Kernel Dynamic' }}</span></div>
      </div>

      <!-- 3. Platform & Virtualization -->
      <div class="p-3 rounded-lg bg-[#060a14] border border-gray-800/80 space-y-1.5">
        <div class="flex items-center justify-between border-b border-gray-800 pb-1.5">
          <span class="font-bold text-purple-300">Platform &amp; Virt</span>
        </div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Platform</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.platform?.platform_label || hw?.platform?.virt || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Vendor</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.platform?.vendor || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Model</span><span class="text-gray-200 font-semibold truncate text-right" :title="hw?.platform?.product">{{ hw?.platform?.product || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">BIOS</span><span class="text-gray-200 font-semibold truncate text-right" :title="hw?.platform?.bios_version">{{ hw?.platform?.bios_version || '-' }}</span></div>
      </div>

      <!-- 4. Operating System -->
      <div class="p-3 rounded-lg bg-[#060a14] border border-gray-800/80 space-y-1.5">
        <div class="flex items-center justify-between border-b border-gray-800 pb-1.5">
          <span class="font-bold text-amber-300">Operating System</span>
        </div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Distro</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.os?.os_name || server?.os_label || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Kernel</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.os?.kernel || server?.kernel || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Hostname</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.os?.hostname || server?.hostname || '-' }}</span></div>
        <div class="flex justify-between gap-2"><span class="text-gray-500">Boot Time</span><span class="text-gray-200 font-semibold truncate text-right">{{ hw?.os?.boot_time || '-' }}</span></div>
      </div>
    </div>

    <!-- Storage Devices Sub-Table -->
    <div v-if="(hw?.disks || []).length > 0" class="pt-1 overflow-x-auto">
      <div class="flex items-center justify-between mb-2">
        <span class="text-[11px] font-bold text-gray-300 uppercase tracking-wider">Storage Devices</span>
        <span class="text-[10px] text-gray-400">{{ hw.disks.length }} disk(s)</span>
      </div>
      <table class="w-full text-left text-xs border-collapse">
        <thead>
          <tr class="border-b border-cyan-500/20 text-gray-400 uppercase font-bold tracking-wider">
            <th class="pb-1.5">{{ t('th_device') }}</th>
            <th class="pb-1.5">{{ t('th_capacity') }}</th>
            <th class="pb-1.5">{{ t('th_media_type') }}</th>
            <th class="pb-1.5">{{ t('th_smart_health') }}</th>
            <th class="pb-1.5">{{ t('th_temp_c') }}</th>
            <th class="pb-1.5">{{ t('th_wearout') }}</th>
            <th class="pb-1.5">{{ t('th_model_vendor') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-800/40">
          <tr v-for="(dk, i) in hw.disks" :key="i" class="hover:bg-cyan-950/20">
            <td class="py-1.5 text-cyan-300 font-semibold">{{ dk.name || '-' }}</td>
            <td class="py-1.5 text-gray-200">{{ dk.size || '-' }}</td>
            <td class="py-1.5">
              <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-cyan-950/70 text-cyan-300 border border-cyan-800/60">{{ dk.type || '-' }}</span>
            </td>
            <td class="py-1.5">
              <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-gray-900 text-gray-300 border border-gray-700">{{ dk.smart?.status_label || dk.smart?.health || '-' }}</span>
            </td>
            <td class="py-1.5 text-gray-300">{{ dk.smart?.temp_c !== null && dk.smart?.temp_c !== undefined ? `${dk.smart.temp_c}°C` : '—' }}</td>
            <td class="py-1.5 text-gray-300">{{ (dk.smart?.wearout_remaining ?? dk.smart?.wearout_pct) !== null && (dk.smart?.wearout_remaining ?? dk.smart?.wearout_pct) !== undefined ? `${dk.smart?.wearout_remaining ?? dk.smart?.wearout_pct}%` : '—' }}</td>
            <td class="py-1.5 text-gray-400">{{ dk.model || '-' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../../../i18n'
import { formatBytes } from '../../../utils/formatters'

const props = defineProps({ server: { type: Object, default: null } })
const { t } = useI18n()
const hw = computed(() => props.server?.hardware || {})
</script>
